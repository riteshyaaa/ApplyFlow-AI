import asyncio
import json
from uuid import UUID

import pytest
from sqlalchemy import select

from backend.app.database.models import AnonymousSession
from backend.app.database.workflow_models import WorkflowEvent
from backend.app.observability.projection import project_event
from backend.app.observability.streaming import StreamLimits, parse_cursor, stream_events
from backend.app.workflows.exceptions import WorkflowConflict
from backend.app.workflows.schemas import RunInput
from backend.tests.test_workflow_api import api
from backend.tests.test_workflow_execution import workflow


class Connection:
    disconnected = False
    async def is_disconnected(self):
        return self.disconnected


def configure(store):
    store.settings = store.settings.model_copy(update={"sse_poll_seconds": 0.02, "sse_heartbeat_seconds": 0.05, "sse_max_age_seconds": 0.15})


def generator(store, owner, run, cursor=0, connection=None):
    limits = StreamLimits()
    token = limits.acquire(owner, store.settings)
    return stream_events(connection or Connection(), store, owner, run, cursor, limits, token), limits


def decode(chunks):
    return [json.loads(line[6:]) for chunk in chunks if "event: workflow_event" in chunk for line in chunk.splitlines() if line.startswith("data: ")]


@pytest.mark.parametrize("raw", ["-1", "", "abc", "1.1", "١", "1\nid:evil", "9" * 30])
def test_malformed_cursors(raw):
    with pytest.raises(ValueError):
        parse_cursor(raw, UUID(int=1), 10)


def test_bound_foreign_and_future_cursor_semantics():
    run = UUID(int=1)
    assert parse_cursor(None, run, 10) == 0
    assert parse_cursor("10", run, 10) == 10
    assert parse_cursor(f"{run}:3", run, 10) == 3
    for value, bound in [(f"{UUID(int=2)}:3", None), ("11", None), ("3", UUID(int=2))]:
        with pytest.raises(WorkflowConflict):
            parse_cursor(value, run, 10, bound)


def test_stream_auth_cursor_framing_heartbeat_and_limits(api):
    from fastapi.testclient import TestClient
    browser, store, app = api
    configure(store)
    client, owner, headers = browser()
    run = client.post("/api/v1/runs", json={"idempotency_key": "stream-api-001"}, headers=headers).json()["id"]
    other, _, _ = browser()
    with TestClient(app, base_url="https://testserver") as anonymous:
        assert anonymous.get(f"/api/v1/runs/{run}/events").status_code == 401
    assert other.get(f"/api/v1/runs/{run}/events").status_code == 404
    assert client.get(f"/api/v1/runs/{run}/events?cursor=999999").status_code == 409
    assert client.get(f"/api/v1/runs/{run}/events?cursor=nope").status_code == 422
    response = client.get(f"/api/v1/runs/{run}/events")
    assert response.status_code == 200 and response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["cache-control"] == "no-store" and response.headers["x-accel-buffering"] == "no"
    assert ": heartbeat\n\n" in response.text and response.text.endswith("\n\n")
    assert [v["sequence_number"] for v in decode(response.text.split("\n\n"))] == [1, 2]
    replay = client.get(f"/api/v1/runs/{run}/events?cursor=0", headers={"Last-Event-ID": f"{run}:1"})
    assert [v["sequence_number"] for v in decode(replay.text.split("\n\n"))] == [2]
    assert not app.state.stream_limits.tokens
    token = app.state.stream_limits.acquire(UUID(owner["id"]), store.settings.model_copy(update={"sse_session_limit": 1}))
    old = store.settings
    store.settings = old.model_copy(update={"sse_session_limit": 1})
    try:
        assert client.get(f"/api/v1/runs/{run}/events").status_code == 429
    finally:
        app.state.stream_limits.release(token)


def test_commit_during_replay_has_no_missing_or_duplicate_events(workflow):
    store, owner = workflow
    configure(store)
    store.settings = store.settings.model_copy(update={"sse_batch_size": 1, "sse_max_age_seconds": 3})
    run, _ = store.create(owner, RunInput(idempotency_key="stream-race-001"))
    async def exercise():
        stream, limits = generator(store, owner, run.id)
        chunks = [await anext(stream), await anext(stream)]
        store.cancel(owner, run.id)  # Commit while the initial page is delivering.
        chunks += [chunk async for chunk in stream]
        assert not limits.tokens
        return chunks
    chunks = asyncio.run(exercise())
    events = decode(chunks)
    assert [e["sequence_number"] for e in events] == list(range(1, store.get(owner, run.id).last_event_sequence + 1))
    assert events[-1]["event_type"] == "workflow.canceled"
    assert '"reason": "terminal"' in chunks[-1]


def test_disconnect_cleanup_and_no_held_connection(workflow):
    from backend.app.database.connection import get_engine
    store, owner = workflow
    run, _ = store.create(owner, RunInput(idempotency_key="stream-cleanup-001"))
    async def exercise():
        connection = Connection()
        stream, limits = generator(store, owner, run.id, connection=connection)
        await anext(stream)
        assert get_engine().pool.checkedout() == 0
        connection.disconnected = True
        assert [chunk async for chunk in stream] == []
        assert not limits.tokens
    asyncio.run(exercise())
    assert store.get(owner, run.id).status == "QUEUED"


@pytest.mark.parametrize("expire", [False, True])
def test_session_revocation_during_stream(workflow, expire):
    from datetime import timedelta
    from backend.app.workflows.repository import database_now
    store, owner = workflow
    run, _ = store.create(owner, RunInput(idempotency_key="stream-revoke-001"))
    async def exercise():
        stream, limits = generator(store, owner, run.id)
        await anext(stream)
        await anext(stream)
        await anext(stream)  # Drain the already-authorized initial batch.
        with store.transaction() as db:
            row = db.get(AnonymousSession, owner)
            if expire:
                row.expires_at = database_now(db) - timedelta(seconds=1)
                row.created_at = row.expires_at - timedelta(days=1)
            else:
                db.delete(row)
        chunks = [chunk async for chunk in stream]
        assert any("authorization_revoked" in chunk for chunk in chunks)
        assert all("workflow_event" not in chunk for chunk in chunks)
        assert not limits.tokens
    asyncio.run(exercise())


def test_explicit_projection_rejects_sensitive_fields(workflow):
    store, owner = workflow
    run, _ = store.create(owner, RunInput(idempotency_key="stream-projection-001"))
    with store.transaction() as db:
        row = db.scalar(select(WorkflowEvent).where(WorkflowEvent.run_id == run.id).limit(1))
        row.event_data = {**row.event_data, "resume_text": "PRIVATE RESUME", "prompt": "PRIVATE PROMPT", "credentials": "PRIVATE KEY",
            "checkpoint_data": {"secret": "PRIVATE CHECKPOINT"}, "message": "PRIVATE RAW ERROR", "status": {},
            "attempt_status": [], "step_key": {}, "error_code": {}, "reason": []}
        event = project_event(row)
        view = event.model_dump_json()
    assert "PRIVATE" not in view and "checkpoint_data" not in view
    assert event.workflow_status == "UNKNOWN" and event.step_key is None and event.metadata.error_code is None


def test_global_stream_limit_is_bounded_and_release_idempotent(workflow):
    store, owner = workflow
    limits = StreamLimits()
    settings = store.settings.model_copy(update={"sse_global_limit": 1})
    token = limits.acquire(owner, settings)
    assert token and limits.acquire(UUID(int=42), settings) is None
    limits.release(token)
    limits.release(token)
    assert not limits.tokens and not limits.owners
