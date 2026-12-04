import asyncio
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.api.workflow_routes import workflow_store
from backend.app.database.connection import get_engine
from backend.app.database.models import AnonymousSession
from backend.app.main import create_app
from backend.app.workflows.adapters import DeterministicDevelopmentAdapter
from backend.app.workflows.engine import WorkflowEngine
from backend.app.workflows.exceptions import OwnershipLost
from backend.app.workflows.schemas import RunInput
from backend.tests.test_workflow_execution import workflow
from backend.tests.workflow_helpers import drain

pytestmark = pytest.mark.integration


@pytest.fixture
def api(workflow):
    store, _ = workflow
    app = create_app()
    app.dependency_overrides[workflow_store] = lambda: store
    owner_ids = []
    clients = []
    def browser():
        client = TestClient(app, base_url="https://testserver")
        session = client.get("/api/v1/session").json()
        owner_ids.append(session["id"])
        clients.append(client)
        return client, session, {"X-CSRF-Token": session["csrf_token"]}
    try:
        yield browser, store, app
    finally:
        for client in clients:
            client.close()
        with Session(get_engine()) as db:
            for owner_id in owner_ids:
                row = db.get(AnonymousSession, owner_id)
                if row:
                    db.delete(row)
            db.commit()


def test_api_creation_202_list_detail_steps_and_cursor_history(api):
    browser, store, _ = api
    client, owner, headers = browser()
    response = client.post("/api/v1/runs", json={"idempotency_key": "api-create-key"}, headers=headers)
    assert response.status_code == 202
    run = response.json()
    assert run["status"] == "QUEUED"
    assert response.headers["location"].endswith(run["id"])
    assert client.get("/api/v1/runs").json()["total"] == 1
    assert client.get(f"/api/v1/runs/{run['id']}").json()["id"] == run["id"]
    steps = client.get(f"/api/v1/runs/{run['id']}/steps").json()
    assert len(steps) == 8 and all(s["status"] == "PENDING" for s in steps)
    page = client.get(f"/api/v1/runs/{run['id']}/history?limit=1").json()
    assert page["has_more"] and len(page["items"]) == 1
    next_page = client.get(f"/api/v1/runs/{run['id']}/history?cursor={page['next_cursor']}").json()
    assert all(e["sequence_number"] > page["next_cursor"] for e in next_page["items"])


def test_concurrent_identical_api_requests_and_conflict(api):
    browser, store, app = api
    client, owner, headers = browser()
    barrier = threading.Barrier(2)
    def submit(_):
        with TestClient(app, base_url="https://testserver") as other:
            other.cookies.update(client.cookies)
            barrier.wait(timeout=3)
            return other.post("/api/v1/runs", json={"idempotency_key": "same-api-request"}, headers=headers)
    with ThreadPoolExecutor(2) as pool:
        responses = list(pool.map(submit, range(2)))
    assert all(r.status_code == 202 for r in responses)
    assert len({r.json()["id"] for r in responses}) == 1
    assert client.get("/api/v1/runs").json()["total"] == 1
    conflict = client.post("/api/v1/runs", json={"idempotency_key": "same-api-request", "configuration": {"max_attempts": 2}}, headers=headers)
    assert conflict.status_code == 409


@pytest.mark.parametrize("suffix,method", [
    ("", "get"), ("/steps", "get"), ("/history", "get"),
    ("/retry", "post"), ("/resume", "post"), ("/cancel", "post"),
])
def test_cross_session_access_is_not_found(api, suffix, method):
    browser, _, _ = api
    first, _, headers = browser()
    run = first.post("/api/v1/runs", json={"idempotency_key": "private-owner-run"}, headers=headers).json()
    second, _, other_headers = browser()
    result = getattr(second, method)(f"/api/v1/runs/{run['id']}{suffix}", headers=other_headers)
    assert result.status_code == 404
    assert second.get("/api/v1/runs").json()["total"] == 0


@pytest.mark.parametrize("suffix", ["retry", "resume", "cancel"])
def test_mutations_require_owner_csrf_and_conflict_states(api, suffix):
    browser, _, _ = api
    client, _, headers = browser()
    run = client.post("/api/v1/runs", json={"idempotency_key": "csrf-protected-run"}, headers=headers).json()
    assert client.post(f"/api/v1/runs/{run['id']}/{suffix}").status_code == 403
    result = client.post(f"/api/v1/runs/{run['id']}/{suffix}", headers=headers)
    assert result.status_code == (200 if suffix == "cancel" else 409)


def test_no_session_and_creation_csrf_are_rejected(api):
    browser, _, app = api
    with TestClient(app, base_url="https://testserver") as unauthenticated:
        assert unauthenticated.get("/api/v1/runs").status_code == 401
    client, _, _ = browser()
    assert client.post("/api/v1/runs", json={"idempotency_key": "without-csrf-key"}).status_code == 403


def test_public_failure_controls_and_invalid_pagination_rejected(api):
    browser, _, _ = api
    client, _, headers = browser()
    assert client.post("/api/v1/runs", json={"idempotency_key": "untrusted-failure", "injection": {"scenario": "permanent"}}, headers=headers).status_code == 422
    assert client.get("/api/v1/runs?limit=0").status_code == 422
    assert client.get("/api/v1/runs?status=UNKNOWN").status_code == 422


def test_session_deletion_cascades_active_runs_and_fences_worker(api):
    browser, store, _ = api
    client, owner, headers = browser()
    response = client.post("/api/v1/runs", json={"idempotency_key": "session-delete-active"}, headers=headers)
    import uuid
    run_id = uuid.UUID(response.json()["id"])
    lease = store.claim("deletion-worker")
    context = store.start_step(lease)
    result = asyncio.run(DeterministicDevelopmentAdapter().execute(context))
    assert client.delete("/api/v1/session", headers=headers).status_code == 200
    with pytest.raises(OwnershipLost):
        store.complete_step(lease, context, result, 1)
    with pytest.raises(LookupError):
        store.get(owner["id"], run_id)
    assert store.recover() == 0


def test_safe_event_payloads_and_completed_conflicts(api):
    browser, store, _ = api
    client, owner, headers = browser()
    import uuid
    response = client.post("/api/v1/runs", json={"idempotency_key": "event-safety-key"}, headers=headers)
    run_id = uuid.UUID(response.json()["id"])
    assert drain(store, owner["id"], run_id).status == "COMPLETED"
    history = client.get(f"/api/v1/runs/{run_id}/history?limit=200").text
    for forbidden in ("csrf_token", "token_hash", "lease_owner", "engine-sample-v1", "idempotency_key"):
        assert forbidden not in history
    assert client.post(f"/api/v1/runs/{run_id}/cancel", headers=headers).status_code == 409


def test_owner_scoped_idempotency_keys(api):
    browser, _, _ = api
    first, _, first_headers = browser()
    second, _, second_headers = browser()
    a = first.post("/api/v1/runs", json={"idempotency_key": "shared-key-different-owner"}, headers=first_headers)
    b = second.post("/api/v1/runs", json={"idempotency_key": "shared-key-different-owner"}, headers=second_headers)
    assert a.status_code == b.status_code == 202 and a.json()["id"] != b.json()["id"]


def test_persistent_creation_rate_limit_preserves_idempotent_replay(api):
    browser, store, _ = api
    client, _, headers = browser()
    store.settings = store.settings.model_copy(update={"workflow_creation_per_minute": 1})
    first = client.post("/api/v1/runs", json={"idempotency_key": "quota-first-request"}, headers=headers)
    assert first.status_code == 202
    assert client.post("/api/v1/runs", json={"idempotency_key": "quota-first-request"}, headers=headers).status_code == 202
    rejected = client.post("/api/v1/runs", json={"idempotency_key": "quota-second-request"}, headers=headers)
    assert rejected.status_code == 429 and rejected.headers["Retry-After"] == "60"
