import asyncio
import threading
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor

import pytest

from backend.app.workflows.adapters import DeterministicDevelopmentAdapter
from backend.app.workflows.schemas import RunInput
from backend.tests.processing_helpers import analysis
from backend.tests.test_workflow_execution import workflow
from backend.tests.workflow_helpers import drain


def test_snapshot_is_safe_complete_and_measured(workflow):
    store, owner = workflow
    run, _ = analysis(workflow)
    before = store.snapshot(owner, run.id)
    assert before.completed_steps == 0 and before.last_event_sequence == 2
    assert before.workflow_mode == "deterministic_test" and before.definition_supported
    assert all(not s.checkpoint_available and s.duration_ms is None for s in before.steps)
    drain(store, owner, run.id)
    after = store.snapshot(owner, run.id)
    assert after.run.status == "COMPLETED" and after.completed_steps == after.total_steps == 8
    assert after.run.last_event_sequence == after.last_event_sequence
    assert after.results_available and not after.can_cancel
    assert after.steps[1].safe_outputs["skills_count"] > 0
    assert after.timing.active_attempt_ms == sum(a.duration_ms for s in after.steps for a in s.attempts)
    assert all(s.duration_ms == s.attempts[-1].duration_ms for s in after.steps)
    text = after.model_dump_json()
    assert "3 years of professional" not in text and "checkpoint_data" not in text and "token_hash" not in text


def test_snapshot_serializes_with_uncommitted_worker_change(workflow):
    store, owner = workflow
    run, _ = store.create(owner, RunInput(idempotency_key="atomic-snapshot-001"))
    lease = store.claim("snapshot-worker")
    context = store.start_step(lease)
    result = asyncio.run(DeterministicDevelopmentAdapter().execute(context))
    ready, release, reading = threading.Event(), threading.Event(), threading.Event()
    original = store.transaction
    @contextmanager
    def guarded():
        with original() as db:
            yield db
            if threading.current_thread().name.startswith("writer"):
                ready.set()
                assert release.wait(3)
    store.transaction = guarded
    with ThreadPoolExecutor(1, thread_name_prefix="writer") as writer, ThreadPoolExecutor(1) as reader:
        write = writer.submit(store.complete_step, lease, context, result, 7)
        assert ready.wait(3)
        def snapshot():
            reading.set()
            return store.snapshot(owner, run.id)
        read = reader.submit(snapshot)
        assert reading.wait(2)
        release.set()
        write.result(timeout=3)
        snap = read.result(timeout=3)
    assert snap.steps[0].status == "SUCCEEDED" and snap.steps[0].duration_ms == 7
    page, _ = store.observed_history(owner, run.id, 0, 100, snap.last_event_sequence)
    assert page.items[-1].sequence_number == snap.last_event_sequence
    assert page.items[-1].event_type == "step.completed"


def test_snapshot_ownership_attempt_pagination_and_real_history(workflow):
    import uuid
    store, owner = workflow
    run, _ = analysis(workflow)
    drain(store, owner, run.id)
    with pytest.raises(LookupError):
        store.snapshot(uuid.uuid4(), run.id)
    with pytest.raises(LookupError):
        store.attempt_page(uuid.uuid4(), run.id)
    first = store.attempt_page(owner, run.id, limit=3)
    second = store.attempt_page(owner, run.id, limit=3, offset=3)
    assert first.total == 8 and len(first.items) == len(second.items) == 3
    assert first.items[0].step_key == "validate_input"
    summaries = store.run_summaries(owner)
    assert summaries.items[0].workflow_mode == "deterministic_test"
    assert summaries.items[0].completed_steps == summaries.items[0].total_steps == 8
    assert summaries.items[0].duration_ms is not None
