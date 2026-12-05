import asyncio

import pytest

from backend.app.workflows.schemas import TestInjection as Injection
from backend.app.processing.adapter import ResumeAnalysisAdapter
from backend.app.processing.schemas import ProvideInput
from backend.app.workflows.engine import WorkflowEngine
from backend.app.workflows.exceptions import StepFailure
from backend.app.workflows.schemas import RunInput
from backend.tests.processing_helpers import JOB, analysis
from backend.tests.test_observation_streams import decode, generator
from backend.tests.test_workflow_execution import workflow
from backend.tests.workflow_helpers import start_worker, stop_worker, wait_until
from backend.tests.workflow_helpers import drain


def collect(store, owner, run, cursor=0):
    async def exercise():
        stream, limits = generator(store, owner, run, cursor)
        chunks = [chunk async for chunk in stream]
        assert not limits.tokens
        return decode(chunks)
    return asyncio.run(exercise())


@pytest.mark.parametrize("scenario", ["delay", "timeout_once", "rate_limit_once"])
def test_real_worker_stream_success_retry_and_measured_durations(workflow, scenario):
    store, owner = workflow
    store.settings = store.settings.model_copy(update={"sse_poll_seconds": 0.02, "sse_max_age_seconds": 8})
    run, _ = analysis(workflow, injection=Injection(scenario=scenario, delay_seconds=0.2))
    process = start_worker(store)
    try:
        events = collect(store, owner, run.id)
        snapshot = store.snapshot(owner, run.id)
        assert snapshot.run.status == "COMPLETED"
        assert events[-1].get("event_type") == "workflow.completed"
        assert [e["sequence_number"] for e in events] == list(range(1, snapshot.last_event_sequence + 1))
        completed = [e for e in events if e["event_type"] == "step.completed"]
        assert len(completed) == 8
        assert [e["duration_ms"] for e in completed] == [s.duration_ms for s in snapshot.steps]
        if scenario != "delay":
            retries = [e for e in events if e["event_type"] == "step.retry_scheduled"]
            assert retries and retries[0]["metadata"]["next_attempt_at"]
            assert retries[0]["metadata"]["delay_seconds"] > 0
            assert snapshot.steps[5].attempt_count == 2 and snapshot.steps[0].attempt_count == 1
            assert all(step.checkpoint_available and step.attempt_count == 1 for step in snapshot.steps[:5])
    finally:
        stop_worker(process)


def test_stream_reconnect_after_actual_worker_kill(workflow):
    store, owner = workflow
    store.settings = store.settings.model_copy(update={"sse_poll_seconds": 0.02, "sse_max_age_seconds": 8})
    run, _ = analysis(workflow, injection=Injection(scenario="delay", delay_seconds=1))
    process, replacement = start_worker(store), None
    try:
        wait_until(lambda: store.steps(owner, run.id)[5].status == "RUNNING")
        initial = store.snapshot(owner, run.id)
        process.kill()
        process.wait(timeout=2)
        wait_until(lambda: store.recover() > 0)
        replacement = start_worker(store)
        events = collect(store, owner, run.id, initial.last_event_sequence)
        final = store.snapshot(owner, run.id)
        assert final.run.status == "COMPLETED"
        assert any(e["event_type"] == "workflow.interrupted" for e in events)
        assert any(e["event_type"] == "step.interrupted" for e in events)
        assert [s.model_dump() for s in final.steps[:5]] == [s.model_dump() for s in initial.steps[:5]]
        assert events[-1]["sequence_number"] == final.last_event_sequence
    finally:
        stop_worker(process)
        if replacement:
            stop_worker(replacement)


def test_client_disconnect_does_not_stop_real_worker(workflow):
    store, owner = workflow
    store.settings = store.settings.model_copy(update={"sse_poll_seconds": 0.02, "sse_max_age_seconds": 8})
    run, _ = analysis(workflow, injection=Injection(scenario="delay", delay_seconds=0.5))
    process = start_worker(store)
    async def disconnect():
        stream, limits = generator(store, owner, run.id)
        await anext(stream)
        first = decode([await anext(stream)])[0]
        await stream.aclose()
        assert not limits.tokens
        return first["sequence_number"]
    try:
        cursor = asyncio.run(disconnect())
        wait_until(lambda: store.get(owner, run.id).status == "COMPLETED")
        recovered = collect(store, owner, run.id, cursor)
        assert recovered[0]["sequence_number"] == cursor + 1
        assert recovered[-1]["event_type"] == "workflow.completed"
    finally:
        stop_worker(process)


def test_waiting_input_observations_continue_without_repeating_resume(workflow):
    store, owner = workflow
    store.settings = store.settings.model_copy(update={"sse_poll_seconds": 0.02, "sse_max_age_seconds": 0.1})
    run, _ = analysis(workflow, job="")
    async def unavailable(*args):
        raise StepFailure("JOB_INPUT_REQUIRED")
    lease = store.claim("waiting-stream-worker")
    asyncio.run(WorkflowEngine(store, ResumeAnalysisAdapter(store, job_fetcher=unavailable)).process(lease))
    before = store.snapshot(owner, run.id)
    events = collect(store, owner, run.id)
    assert events[-1]["event_type"] == "workflow.waiting_for_input"
    assert before.waiting_reason and not before.can_resume
    store.provide_input(owner, run.id, ProvideInput(idempotency_key="stream-provide-input", description=JOB))
    drain(store, owner, run.id)
    after = store.snapshot(owner, run.id)
    assert [s.model_dump() for s in before.steps[:2]] == [s.model_dump() for s in after.steps[:2]]
    assert after.run.status == "COMPLETED" and after.timing.user_input_wait_ms >= 0
    later = collect(store, owner, run.id, before.last_event_sequence)
    assert any(e["event_type"] == "workflow.resumed" for e in later)


def test_permanent_failure_and_manual_recovery_are_observable(workflow):
    from backend.app.database.workflow_models import WorkflowRun
    store, owner = workflow
    run, _ = store.create(owner, RunInput(idempotency_key="stream-permanent-001"), injection=Injection(scenario="permanent"))
    assert drain(store, owner, run.id).status == "FAILED"
    before = store.snapshot(owner, run.id)
    events = collect(store, owner, run.id)
    assert before.can_retry and before.steps[5].error_code
    assert before.steps[6].status == "SKIPPED" and before.steps[0].checkpoint_available
    assert any(e["event_type"] == "step.failed" for e in events)
    # Trusted isolated test-fixture repair; no public failure-control interface.
    with store.transaction() as db:
        row = db.get(WorkflowRun, run.id)
        row.configuration = {k: v for k, v in row.configuration.items() if k != "_test_injection"}
    store.manual(owner, run.id, "retry")
    drain(store, owner, run.id)
    after = store.snapshot(owner, run.id)
    assert after.run.status == "COMPLETED" and after.steps[5].attempt_count == 2
    assert [s.model_dump() for s in before.steps[:5]] == [s.model_dump() for s in after.steps[:5]]
