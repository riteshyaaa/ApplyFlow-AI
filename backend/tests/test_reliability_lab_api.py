import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.api.workflow_routes import workflow_store
from backend.app.database.connection import get_engine
from backend.app.database.models import AnonymousSession
from backend.app.main import create_app
from backend.app.workflows.schemas import RunInput, SyntheticInput
from backend.tests.test_workflow_execution import workflow
from backend.tests.workflow_helpers import start_worker, stop_worker, wait_until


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
        yield browser, store
    finally:
        for client in clients:
            client.close()
        with Session(get_engine()) as db:
            for owner_id in owner_ids:
                row = db.get(AnonymousSession, owner_id)
                if row:
                    db.delete(row)
            db.commit()


def create_demo(client, headers, scenario, *, key=None, sample="analyst-sample-v1"):
    return client.post(
        "/api/v1/reliability-lab/runs",
        json={
            "idempotency_key": key or f"lab-{uuid.uuid4().hex}",
            "sample_id": sample,
            "scenario_id": scenario,
        },
        headers=headers,
    )


def test_public_catalog_only_contains_fictional_content_and_named_scenarios(api):
    browser, _ = api
    client, _, _ = browser()
    response = client.get("/api/v1/reliability-lab/catalog")
    assert response.status_code == 200
    catalog = response.json()
    assert {sample["id"] for sample in catalog["samples"]} == {
        "analyst-sample-v1", "designer-sample-v1",
    }
    assert {scenario["id"] for scenario in catalog["scenarios"]} == {
        "timeout_retry", "rate_limit_retry", "manual_retry",
        "pause_resume", "cancel_running_step",
    }
    assert "fictional" in catalog["data_notice"].lower()
    assert "live ai" in catalog["data_notice"].lower()
    assert all(sample["disclaimer"] for sample in catalog["samples"])


def test_create_requires_owner_csrf_and_rejects_arbitrary_controls(api):
    browser, _ = api
    client, _, headers = browser()
    body = {
        "idempotency_key": "lab-safe-create",
        "sample_id": "analyst-sample-v1",
        "scenario_id": "manual_retry",
    }
    assert client.post("/api/v1/reliability-lab/runs", json=body).status_code == 403
    assert client.post(
        "/api/v1/reliability-lab/runs",
        json={**body, "step_key": "persist_results", "delay_seconds": 60},
        headers=headers,
    ).status_code == 422
    assert client.post(
        "/api/v1/reliability-lab/runs",
        json={**body, "scenario_id": "permanent_and_repeat"},
        headers=headers,
    ).status_code == 422
    assert client.post(
        "/api/v1/reliability-lab/runs",
        json={**body, "sample_id": "untrusted-user-content"},
        headers=headers,
    ).status_code == 422


def test_idempotency_active_run_limit_and_owner_isolation(api):
    browser, _ = api
    first, _, first_headers = browser()
    second, _, second_headers = browser()

    created = create_demo(first, first_headers, "manual_retry", key="lab-owner-key")
    replay = create_demo(first, first_headers, "manual_retry", key="lab-owner-key")
    assert created.status_code == replay.status_code == 202
    assert created.json()["run"]["id"] == replay.json()["run"]["id"]
    assert created.headers["idempotency-replayed"] == "false"
    assert replay.headers["idempotency-replayed"] == "true"

    conflict = create_demo(first, first_headers, "pause_resume", key="lab-owner-key")
    assert conflict.status_code == 409
    concurrent = create_demo(first, first_headers, "rate_limit_retry", key="lab-another-key")
    assert concurrent.status_code == 409

    foreign = create_demo(second, second_headers, "manual_retry", key="lab-owner-key")
    assert foreign.status_code == 202
    assert foreign.json()["run"]["id"] != created.json()["run"]["id"]
    assert first.get("/api/v1/reliability-lab/runs").json()["total"] == 1
    assert second.get("/api/v1/reliability-lab/runs").json()["total"] == 1
    assert first.get(f"/api/v1/reliability-lab/runs/{foreign.json()['run']['id']}").status_code == 404

    generic = first.post(
        "/api/v1/runs",
        json={"idempotency_key": "lab-generic-synthetic", "input_data": {"sample_id": "analyst-sample-v1"}},
        headers=first_headers,
    )
    assert generic.status_code == 202
    assert first.get("/api/v1/reliability-lab/runs").json()["total"] == 1


def test_session_deletion_cascades_reliability_runs(api):
    browser, store = api
    client, session, headers = browser()
    created = create_demo(client, headers, "cancel_running_step")
    assert created.status_code == 202
    run_id = uuid.UUID(created.json()["run"]["id"])

    deleted = client.delete("/api/v1/session", headers=headers)
    assert deleted.status_code == 200
    assert client.get("/api/v1/reliability-lab/runs").status_code == 401
    with pytest.raises(LookupError):
        store.get(session["id"], run_id)


@pytest.mark.parametrize(
    "scenario,expected_error",
    [("timeout_retry", "STEP_TIMEOUT"), ("rate_limit_retry", "RATE_LIMITED")],
)
def test_real_worker_persists_automatic_retries(api, scenario, expected_error):
    browser, store = api
    client, session, headers = browser()
    created = create_demo(client, headers, scenario)
    assert created.status_code == 202
    run_id = uuid.UUID(created.json()["run"]["id"])
    process = start_worker(store)
    try:
        def completed_run():
            run = store.get(session["id"], run_id)
            return run if run.status == "COMPLETED" else None

        final = wait_until(completed_run, timeout=18)
        steps = store.steps(session["id"], run_id)
        target = steps[5]
        assert final.final_result["kind"] == "synthetic_engine_verification"
        assert target.attempt_count == 2
        assert [attempt.status for attempt in target.attempts] == ["FAILED", "SUCCEEDED"]
        assert all(attempt.duration_ms is not None for attempt in target.attempts)
        assert target.attempts[0].error_code == expected_error
        assert all(step.attempt_count == 1 for step in steps[:5])
        events = store.history(session["id"], run_id, limit=200).items
        assert any(event.event_type == "step.retry_scheduled" for event in events)
        assert events[-1].event_type == "workflow.completed"
    finally:
        stop_worker(process)


def test_manual_retry_and_pause_resume_use_persisted_controls(api):
    browser, store = api
    client, session, headers = browser()
    process = start_worker(store)
    try:
        failed = create_demo(client, headers, "manual_retry")
        assert failed.status_code == 202
        failed_id = uuid.UUID(failed.json()["run"]["id"])
        wait_until(lambda: store.get(session["id"], failed_id).status == "FAILED", timeout=10)
        before = store.steps(session["id"], failed_id)
        assert before[5].attempt_count == 1 and before[5].status == "FAILED"
        assert all(step.status == "SUCCEEDED" for step in before[:5])
        retried = client.post(f"/api/v1/runs/{failed_id}/retry", headers=headers)
        assert retried.status_code == 200
        wait_until(lambda: store.get(session["id"], failed_id).status == "COMPLETED", timeout=10)
        after = store.steps(session["id"], failed_id)
        assert after[5].attempt_count == 2
        assert [step.checkpoint_data for step in before[:5]] == [step.checkpoint_data for step in after[:5]]

        waiting = create_demo(client, headers, "pause_resume", key=f"lab-{uuid.uuid4().hex}")
        assert waiting.status_code == 202
        waiting_id = uuid.UUID(waiting.json()["run"]["id"])
        wait_until(lambda: store.get(session["id"], waiting_id).status == "WAITING_FOR_INPUT", timeout=10)
        before_resume = store.steps(session["id"], waiting_id)
        assert all(step.status == "SUCCEEDED" for step in before_resume[:5])
        resumed = client.post(f"/api/v1/runs/{waiting_id}/resume", headers=headers)
        assert resumed.status_code == 200
        wait_until(lambda: store.get(session["id"], waiting_id).status == "COMPLETED", timeout=10)
        after_resume = store.steps(session["id"], waiting_id)
        assert after_resume[5].attempt_count == 2
        assert [step.checkpoint_data for step in before_resume[:5]] == [step.checkpoint_data for step in after_resume[:5]]
    finally:
        stop_worker(process)


def test_cancel_uses_real_worker_and_keeps_completed_checkpoints(api):
    browser, store = api
    client, session, headers = browser()
    created = create_demo(client, headers, "cancel_running_step")
    assert created.status_code == 202
    run_id = uuid.UUID(created.json()["run"]["id"])
    process = start_worker(store)
    try:
        wait_until(lambda: store.steps(session["id"], run_id)[5].status == "RUNNING", timeout=10)
        before = store.steps(session["id"], run_id)
        response = client.post(f"/api/v1/runs/{run_id}/cancel", headers=headers)
        assert response.status_code == 200
        wait_until(lambda: store.get(session["id"], run_id).status == "CANCELED", timeout=10)
        after = store.steps(session["id"], run_id)
        assert all(step.status == "SUCCEEDED" for step in after[:5])
        assert [step.checkpoint_data for step in before[:5]] == [step.checkpoint_data for step in after[:5]]
        assert after[5].status == "CANCELED"
    finally:
        stop_worker(process)


def test_public_demo_survives_actual_worker_crash_and_replacement(api):
    browser, store = api
    client, session, headers = browser()
    created = create_demo(client, headers, "cancel_running_step")
    assert created.status_code == 202
    run_id = uuid.UUID(created.json()["run"]["id"])
    original = start_worker(store)
    replacement = None
    try:
        wait_until(lambda: store.steps(session["id"], run_id)[5].status == "RUNNING", timeout=10)
        checkpoint_snapshot = [step.checkpoint_data for step in store.steps(session["id"], run_id)[:5]]
        original.kill()
        original.wait(timeout=3)
        wait_until(lambda: store.recover() > 0, timeout=10)
        replacement = start_worker(store)
        wait_until(lambda: store.get(session["id"], run_id).status == "COMPLETED", timeout=12)
        final_steps = store.steps(session["id"], run_id)
        assert [step.checkpoint_data for step in final_steps[:5]] == checkpoint_snapshot
        assert final_steps[5].attempt_count == 2
        event_types = [event.event_type for event in store.history(session["id"], run_id, limit=200).items]
        assert "workflow.interrupted" in event_types
        assert "step.interrupted" in event_types
        assert event_types[-1] == "workflow.completed"
    finally:
        stop_worker(original)
        if replacement:
            stop_worker(replacement)
