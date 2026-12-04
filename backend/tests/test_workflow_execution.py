import asyncio
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.database.connection import get_engine
from backend.app.database.models import AnonymousSession
from backend.app.database.workflow_models import StepAttempt, WorkflowEvent, WorkflowRun, WorkflowStep
from backend.app.services.sessions import create_session
from backend.app.workflows.adapters import DeterministicDevelopmentAdapter
from backend.app.workflows.definitions import DEVELOPMENT_WORKFLOW
from backend.app.workflows.engine import WorkflowEngine
from backend.app.workflows.exceptions import CheckpointCommitError, OwnershipLost, WorkflowConflict
from backend.app.workflows.schemas import RunInput, TestInjection as Injection
from backend.app.workflows.store import WorkflowStore
from backend.tests.workflow_helpers import drain, start_worker, stop_worker, wait_until

pytestmark = pytest.mark.integration


@pytest.fixture
def workflow():
    settings = get_settings().model_copy(update={
        "app_environment": "test", "workflow_test_controls": True,
        "worker_lease_seconds": 0.6, "worker_heartbeat_seconds": 0.05,
    })
    with Session(get_engine()) as db:
        owner, _ = create_session(db, settings)
        owner_id = owner.id
    store = WorkflowStore(settings=settings, queue_name="test-" + uuid.uuid4().hex)
    try:
        yield store, owner_id
    finally:
        with Session(get_engine()) as db:
            owner = db.get(AnonymousSession, owner_id)
            if owner:
                db.delete(owner)
                db.commit()


def make(workflow, scenario=None, step="generate_materials", **policy):
    store, owner = workflow
    payload = RunInput(idempotency_key="test-" + uuid.uuid4().hex, configuration={
        "backoff_base_seconds": 0.01, "max_retry_delay_seconds": 0.05, **policy,
    })
    injection = Injection(scenario=scenario, step_key=step) if scenario else None
    return store.create(owner, payload, injection=injection)[0]


def test_A_all_eight_steps_checkpoints_durations_and_order(workflow):
    store, owner = workflow
    run = make(workflow)
    assert run.status == "QUEUED" and run.started_at is None
    final = drain(store, owner, run.id)
    assert final.status == "COMPLETED"
    steps = store.steps(owner, run.id)
    assert tuple(step.step_key for step in steps) == DEVELOPMENT_WORKFLOW.steps
    assert all(step.status == "SUCCEEDED" and step.attempt_count == 1 for step in steps)
    assert all(step.checkpoint_data and step.duration_ms >= 0 and step.attempts[0].status == "SUCCEEDED" for step in steps)
    for index, step in enumerate(steps):
        assert step.checkpoint_data["dependency_markers"] == list(range(1, index + 1))
    events = store.history(owner, run.id, limit=200).items
    assert [e.sequence_number for e in events] == list(range(1, len(events) + 1))
    assert [e.event_data["step_key"] for e in events if e.event_type == "step.completed"] == list(DEVELOPMENT_WORKFLOW.steps)
    assert events[-1].event_type == "workflow.completed"
    assert final.final_result["completed_steps"] == 8
    assert (final.completed_at - final.started_at).total_seconds() >= sum(s.duration_ms for s in steps) / 1000


@pytest.mark.parametrize("scenario", ["timeout_once", "rate_limit_once"])
def test_B_transient_failure_retries_without_repeating_checkpoints(workflow, scenario):
    store, owner = workflow
    run = make(workflow, scenario, backoff_base_seconds=0.5, max_retry_delay_seconds=1)
    lease = store.claim("initial-worker")
    asyncio.run(WorkflowEngine(store).process(lease))
    retry = store.get(owner, run.id)
    assert retry.status == "RETRYING" and retry.next_attempt_at is not None
    assert store.claim("too-early-worker") is None
    assert drain(store, owner, run.id).status == "COMPLETED"
    steps = store.steps(owner, run.id)
    assert [s.attempt_count for s in steps] == [1, 1, 1, 1, 1, 2, 1, 1]
    assert [a.status for a in steps[5].attempts] == ["FAILED", "SUCCEEDED"]
    assert any(e.event_type == "step.retry_scheduled" for e in store.history(owner, run.id, limit=200).items)


def test_C_permanent_failure_preserves_completed_dependencies(workflow):
    store, owner = workflow
    run = make(workflow, "permanent")
    assert drain(store, owner, run.id).status == "FAILED"
    steps = store.steps(owner, run.id)
    assert all(s.status == "SUCCEEDED" and s.checkpoint_data for s in steps[:5])
    assert steps[5].status == "FAILED" and steps[5].attempt_count == 1
    assert all(s.status == "SKIPPED" and not s.attempts for s in steps[6:])
    assert store.get(owner, run.id).final_result is None


def test_retry_exhaustion_and_manual_new_cycle_preserves_history(workflow):
    store, owner = workflow
    run = make(workflow, "transient_always", max_attempts=2)
    assert drain(store, owner, run.id).status == "FAILED"
    assert store.steps(owner, run.id)[5].attempt_count == 2
    store.manual(owner, run.id, "retry")
    assert drain(store, owner, run.id).status == "FAILED"
    steps = store.steps(owner, run.id)
    assert steps[5].attempt_count == 4 and steps[5].cycle_attempt_count == 2
    assert len(steps[5].attempts) == 4
    assert all(s.attempt_count == 1 for s in steps[:5])


def test_manual_recovery_after_problem_resolved(workflow):
    store, owner = workflow
    run = make(workflow, "permanent")
    drain(store, owner, run.id)
    # A trusted operator resolves the test adapter fault, never a public endpoint.
    with store.transaction() as db:
        row = db.get(WorkflowRun, run.id)
        row.configuration = {k: v for k, v in row.configuration.items() if not k.startswith("_")}
    store.manual(owner, run.id, "retry")
    assert drain(store, owner, run.id).status == "COMPLETED"
    assert store.steps(owner, run.id)[5].attempt_count == 2


@pytest.mark.parametrize("scenario,code,attempts", [
    ("invalid_output", "INVALID_STRUCTURED_OUTPUT", 1),
    ("step_timeout", "STEP_TIMEOUT", 3),
])
def test_structured_validation_and_step_timeouts(workflow, scenario, code, attempts):
    store, owner = workflow
    run = make(workflow, scenario, step_timeout_seconds=0.05)
    result = drain(store, owner, run.id)
    assert result.status == "FAILED" and result.error_code == code
    step = store.steps(owner, run.id)[5]
    assert step.attempt_count == attempts and step.checkpoint_data is None


def test_waiting_for_input_requires_explicit_resume(workflow):
    store, owner = workflow
    run = make(workflow, "wait_for_input")
    assert drain(store, owner, run.id).status == "WAITING_FOR_INPUT"
    store.manual(owner, run.id, "resume")
    assert drain(store, owner, run.id).status == "COMPLETED"


def test_D_actual_process_kill_and_restart_preserves_checkpoints(workflow):
    store, owner = workflow
    injection = Injection(scenario="delay", step_key="extract_requirements", delay_seconds=1.5)
    run, _ = store.create(owner, RunInput(idempotency_key="crash-" + uuid.uuid4().hex), injection=injection)
    process = start_worker(store)
    replacement = None
    try:
        wait_until(lambda: store.steps(owner, run.id)[3].status == "RUNNING")
        before = [s.model_dump() for s in store.steps(owner, run.id)[:3]]
        process.kill()
        process.wait(timeout=2)
        assert [s.model_dump() for s in store.steps(owner, run.id)[:3]] == before
        wait_until(lambda: store.recover() > 0)
        interrupted = store.steps(owner, run.id)[3]
        assert interrupted.attempts[0].status == "INTERRUPTED"
        replacement = start_worker(store)
        wait_until(lambda: store.get(owner, run.id).status == "COMPLETED")
        assert [s.model_dump() for s in store.steps(owner, run.id)[:3]] == before
        assert store.steps(owner, run.id)[3].attempt_count == 2
        assert any(e.event_type == "workflow.interrupted" for e in store.history(owner, run.id, limit=200).items)
    finally:
        stop_worker(process)
        if replacement:
            stop_worker(replacement)


def test_E_two_worker_processes_never_duplicate_execution(workflow):
    store, owner = workflow
    run = make(workflow, "delay")
    processes = [start_worker(store), start_worker(store)]
    try:
        wait_until(lambda: store.get(owner, run.id).status == "COMPLETED")
        assert all(s.attempt_count == 1 for s in store.steps(owner, run.id))
        assert sum(e.event_type == "workflow.completed" for e in store.history(owner, run.id, limit=200).items) == 1
    finally:
        for process in processes:
            stop_worker(process)


def test_concurrent_claims_and_stale_worker_fencing(workflow):
    store, owner = workflow
    run = make(workflow)
    barrier = threading.Barrier(2)
    def claim(name):
        barrier.wait(timeout=3)
        return store.claim(name)
    with ThreadPoolExecutor(2) as pool:
        leases = list(pool.map(claim, ["first", "second"]))
    assert sum(l is not None for l in leases) == 1
    old = next(l for l in leases if l)
    context = store.start_step(old)
    result = asyncio.run(DeterministicDevelopmentAdapter().execute(context))
    with store.transaction() as db:
        row = db.get(WorkflowRun, run.id)
        row.lease_expires_at = row.created_at - timedelta(seconds=1)
    assert store.recover() == 1
    fresh = store.claim("new-owner")
    assert fresh.generation > old.generation
    with pytest.raises(OwnershipLost):
        store.complete_step(old, context, result, 1)
    with pytest.raises(OwnershipLost):
        store.heartbeat(old)
    asyncio.run(WorkflowEngine(store).process(fresh))
    assert store.get(owner, run.id).status == "COMPLETED"


def test_heartbeat_renews_lease_and_prevents_recovery(workflow):
    store, owner = workflow
    run = make(workflow)
    lease = store.claim("heartbeat-owner")
    with store.transaction() as db:
        before = db.get(WorkflowRun, run.id).lease_expires_at
    store.heartbeat(lease)
    with store.transaction() as db:
        assert db.get(WorkflowRun, run.id).lease_expires_at > before
    assert store.recover() == 0


def test_retry_schedule_survives_actual_worker_restart(workflow):
    store, owner = workflow
    run = make(workflow, "timeout_once", backoff_base_seconds=0.5, max_retry_delay_seconds=1)
    process = start_worker(store, once=True)
    try:
        assert process.wait(timeout=6) == 0
        pending = store.get(owner, run.id)
        assert pending.status == "RETRYING" and pending.next_attempt_at
        checkpoints = [s.checkpoint_data for s in store.steps(owner, run.id)[:5]]
        replacement = start_worker(store)
        try:
            wait_until(lambda: store.get(owner, run.id).status == "COMPLETED")
            assert [s.checkpoint_data for s in store.steps(owner, run.id)[:5]] == checkpoints
        finally:
            stop_worker(replacement)
    finally:
        stop_worker(process)


def test_F_concurrent_idempotency_and_conflicting_payloads(workflow):
    store, owner = workflow
    payload = RunInput(idempotency_key="concurrent-duplicate")
    barrier = threading.Barrier(2)
    def create(_):
        barrier.wait(timeout=3)
        return store.create(owner, payload)
    with ThreadPoolExecutor(2) as pool:
        responses = list(pool.map(create, range(2)))
    assert len({row.id for row, _ in responses}) == 1
    assert sum(created for _, created in responses) == 1
    assert store.list(owner).total == 1
    assert len(store.steps(owner, responses[0][0].id)) == 8
    with pytest.raises(WorkflowConflict):
        store.create(owner, payload.model_copy(update={"configuration": payload.configuration.model_copy(update={"max_attempts": 2})}))


def test_G_cancellation_during_actual_execution(workflow):
    store, owner = workflow
    run = make(workflow, "delay")
    process = start_worker(store)
    try:
        wait_until(lambda: store.steps(owner, run.id)[5].status == "RUNNING")
        store.cancel(owner, run.id)
        wait_until(lambda: store.get(owner, run.id).status == "CANCELED")
        steps = store.steps(owner, run.id)
        assert all(s.checkpoint_data for s in steps[:5])
        assert all(s.status == "CANCELED" for s in steps[5:])
        assert steps[6].attempt_count == 0
        assert store.get(owner, run.id).final_result is None
    finally:
        stop_worker(process)


@pytest.mark.parametrize("state", ["QUEUED", "RETRYING", "INTERRUPTED"])
def test_cancellation_outside_active_execution(workflow, state):
    store, owner = workflow
    run = make(workflow, "timeout_once" if state == "RETRYING" else None)
    if state != "QUEUED":
        lease = store.claim("cancel-owner")
        if state == "RETRYING":
            asyncio.run(WorkflowEngine(store).process(lease))
        else:
            store.start_step(lease)
            store.interrupt_owned(lease)
    assert store.cancel(owner, run.id).status == "CANCELED"
    assert store.recover() == 0
    assert store.claim("unexpected") is None


def test_H_checkpoint_and_event_rollback_then_safe_recovery(workflow):
    store, owner = workflow
    run = make(workflow, "checkpoint_failure", step="validate_input")
    lease = store.claim("rollback-owner")
    context = store.start_step(lease)
    result = asyncio.run(DeterministicDevelopmentAdapter().execute(context))
    with pytest.raises(CheckpointCommitError):
        store.complete_step(lease, context, result, 5)
    step = store.steps(owner, run.id)[0]
    assert step.status == "RUNNING" and step.checkpoint_data is None
    assert step.attempts[0].status == "RUNNING"
    assert not any(e.event_type == "step.completed" for e in store.history(owner, run.id).items)
    store.interrupt_owned(lease)
    assert drain(store, owner, run.id).status == "COMPLETED"


def test_checkpoint_failure_uses_persisted_retry_policy(workflow):
    store, owner = workflow
    run = make(workflow, "checkpoint_failure")
    assert drain(store, owner, run.id).status == "COMPLETED"
    steps = store.steps(owner, run.id)
    assert steps[5].attempt_count == 2
    assert steps[5].attempts[0].error_code == "CHECKPOINT_WRITE_FAILED"


def test_repeated_final_commit_and_terminal_retry_are_rejected(workflow):
    store, owner = workflow
    run = make(workflow)
    lease = store.claim("one-final")
    for _ in range(8):
        context = store.start_step(lease)
        result = asyncio.run(DeterministicDevelopmentAdapter().execute(context))
        store.complete_step(lease, context, result, 1)
    with pytest.raises(OwnershipLost):
        store.complete_step(lease, context, result, 1)
    with pytest.raises(WorkflowConflict):
        store.manual(owner, run.id, "retry")
    assert sum(e.event_type == "workflow.completed" for e in store.history(owner, run.id, limit=200).items) == 1


def test_graceful_shutdown_checkpoints_remain_recoverable(workflow):
    store, owner = workflow
    run = make(workflow, "delay", step="extract_requirements")
    process = start_worker(store)
    try:
        wait_until(lambda: store.steps(owner, run.id)[3].status == "RUNNING")
        process.terminate()
        assert process.wait(timeout=3) == 0
        assert store.get(owner, run.id).status == "INTERRUPTED"
        assert all(s.checkpoint_data for s in store.steps(owner, run.id)[:3])
        assert drain(store, owner, run.id).status == "COMPLETED"
    finally:
        stop_worker(process)


def test_database_constraints_block_duplicate_sequences_attempts_steps(workflow):
    store, owner = workflow
    run = make(workflow)
    lease = store.claim("constraint-owner")
    store.start_step(lease)
    step = store.steps(owner, run.id)[0]
    with pytest.raises(IntegrityError):
        with store.transaction() as db:
            db.add(WorkflowStep(run_id=run.id, step_key=step.step_key, step_order=0))
    with pytest.raises(IntegrityError):
        with store.transaction() as db:
            original = db.scalar(select(StepAttempt).where(StepAttempt.step_id == step.id))
            db.add(StepAttempt(step_id=step.id, attempt_number=1, status="RUNNING", started_at=original.started_at))
    with pytest.raises(IntegrityError):
        with store.transaction() as db:
            original = db.scalar(select(WorkflowEvent).where(WorkflowEvent.run_id == run.id).limit(1))
            db.add(WorkflowEvent(run_id=run.id, sequence_number=1, event_type="duplicate", event_data={}, created_at=original.created_at))


def test_injection_is_unavailable_without_explicit_test_settings(workflow):
    store, owner = workflow
    ordinary = WorkflowStore(queue_name=store.queue_name)
    with pytest.raises(ValueError):
        ordinary.create(owner, RunInput(idempotency_key="blocked-injection"), injection=Injection(scenario="permanent"))


def test_unsupported_persisted_definition_fails_without_retry_loop(workflow):
    store, owner = workflow
    run = make(workflow)
    with store.transaction() as db:
        db.get(WorkflowRun, run.id).workflow_version = 999
    result = drain(store, owner, run.id)
    assert result.status == "FAILED" and result.error_code == "PERMANENT_CONFIGURATION_ERROR"
    assert store.claim("must-not-spin") is None


def test_long_retry_after_is_not_retried_early_or_beyond_policy(workflow):
    from backend.app.workflows.exceptions import StepFailure
    store, owner = workflow
    run = make(workflow)
    lease = store.claim("retry-after-worker")
    context = store.start_step(lease)
    store.fail_step(lease, context, StepFailure("RATE_LIMITED", retryable=True, retry_after=1000), 1)
    final = store.get(owner, run.id)
    assert final.status == "FAILED" and final.error_code == "RETRY_AFTER_EXCEEDS_POLICY"
    assert final.next_attempt_at is None


def test_interruptions_also_consume_the_three_total_attempt_budget(workflow):
    store, owner = workflow
    run = make(workflow)
    for attempt_number in range(1, 4):
        lease = store.claim(f"interrupted-worker-{attempt_number}")
        store.start_step(lease)
        store.interrupt_owned(lease)
        store.recover()
    final = store.get(owner, run.id)
    assert final.status == "FAILED" and final.error_code == "RETRY_BUDGET_EXHAUSTED"
    assert store.steps(owner, run.id)[0].attempt_count == 3
    assert store.claim("no-fourth-attempt") is None
    store.manual(owner, run.id, "retry")
    assert drain(store, owner, run.id).status == "COMPLETED"
    assert store.steps(owner, run.id)[0].attempt_count == 4
