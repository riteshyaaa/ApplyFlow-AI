from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID

from sqlalchemy import and_, func, or_, select

from backend.app.database.models import AnonymousSession
from backend.app.database.workflow_models import StepAttempt, WorkflowRun
from backend.app.workflows.events import change_run, change_step, emit
from backend.app.workflows.exceptions import CancellationRequested, OwnershipLost
from backend.app.workflows.repository import cancel_locked, database_now, ordered_steps, release
from backend.app.workflows.retries import MESSAGES
from backend.app.workflows.schemas import RetryPolicy


@dataclass(frozen=True)
class Lease:
    run_id: UUID
    worker_id: str
    generation: int


def owned_lease(db, lease, *, allow_cancellation=False):
    run = db.scalar(select(WorkflowRun).where(WorkflowRun.id == lease.run_id).with_for_update())
    now = database_now(db)
    if run is None or run.status != "RUNNING" or run.lease_owner != lease.worker_id or run.lease_generation != lease.generation or run.lease_expires_at is None or run.lease_expires_at <= now:
        raise OwnershipLost()
    if run.cancellation_requested and not allow_cancellation:
        raise CancellationRequested()
    return run, now


def interrupt_locked(db, run, now, reason):
    steps = ordered_steps(db, run.id)
    exhausted = False
    for step in steps:
        if step.status == "RUNNING":
            attempt = db.scalar(select(StepAttempt).where(StepAttempt.step_id == step.id, StepAttempt.attempt_number == step.attempt_count))
            attempt.status, attempt.completed_at = "INTERRUPTED", now
            attempt.duration_ms = max(0, int((now - attempt.started_at).total_seconds() * 1000))
            attempt.error_code, attempt.error_message = "WORKER_INTERRUPTED", "Execution was interrupted before a durable checkpoint."
            change_step(db, run, step, "RETRYING", "step.interrupted", now, duration_ms=attempt.duration_ms, duration_source="wall_clock_interrupted")
            policy = RetryPolicy.model_validate({k: v for k, v in run.configuration.items() if not k.startswith("_")})
            if step.cycle_attempt_count >= policy.max_attempts:
                exhausted = True
                step.error_code, step.error_message = "RETRY_BUDGET_EXHAUSTED", MESSAGES["RETRY_BUDGET_EXHAUSTED"]
                change_step(db, run, step, "FAILED", "step.failed", now, error_code=step.error_code, message=step.error_message, retry_eligible=False, attempt=step.attempt_count)
    change_run(db, run, "INTERRUPTED", "workflow.interrupted", now, reason=reason)
    if exhausted:
        for step in steps:
            if step.status == "PENDING":
                change_step(db, run, step, "SKIPPED", "step.skipped", now, reason="retry_budget_exhausted")
        run.error_code, run.error_message = "RETRY_BUDGET_EXHAUSTED", MESSAGES["RETRY_BUDGET_EXHAUSTED"]
        run.completed_at = now
        change_run(db, run, "FAILED", "workflow.failed", now, error_code=run.error_code, message=run.error_message)
    run.lease_generation += 1
    release(run)


class LeaseOperations:
    def claim(self, worker_id: str):
        with self.transaction() as db:
            now = database_now(db)
            candidate = select(WorkflowRun).join(AnonymousSession, AnonymousSession.id == WorkflowRun.owner_id).where(
                WorkflowRun.queue_name == self.queue_name,
                AnonymousSession.expires_at > now,
                or_(WorkflowRun.status == "QUEUED", and_(WorkflowRun.status == "RETRYING", WorkflowRun.next_attempt_at <= now)),
            ).order_by(WorkflowRun.created_at, WorkflowRun.id).with_for_update(skip_locked=True, of=WorkflowRun).limit(1)
            run = db.scalar(candidate)
            if run is None:
                return None
            if run.cancellation_requested:
                cancel_locked(db, run, now)
                return None
            started = run.started_at is not None
            change_run(db, run, "RUNNING", "workflow.resumed" if started else "workflow.started", now, reason="worker_claim")
            run.started_at = run.started_at or now
            run.lease_generation += 1
            run.lease_owner, run.heartbeat_at = worker_id, now
            run.lease_expires_at = now + timedelta(seconds=self.settings.worker_lease_seconds)
            run.next_attempt_at = None
            return Lease(run.id, worker_id, run.lease_generation)

    def heartbeat(self, lease):
        with self.transaction() as db:
            run, now = owned_lease(db, lease)
            run.heartbeat_at = now
            run.lease_expires_at = now + timedelta(seconds=self.settings.worker_lease_seconds)

    def cancel_owned(self, lease):
        with self.transaction() as db:
            run, now = owned_lease(db, lease, allow_cancellation=True)
            if not run.cancellation_requested:
                raise OwnershipLost()
            cancel_locked(db, run, now)

    def interrupt_owned(self, lease):
        with self.transaction() as db:
            run, now = owned_lease(db, lease, allow_cancellation=True)
            if run.cancellation_requested:
                cancel_locked(db, run, now)
            else:
                interrupt_locked(db, run, now, "graceful_shutdown")

    def recover(self, limit=50):
        count = 0
        with self.transaction() as db:
            now = database_now(db)
            runs = db.scalars(select(WorkflowRun).where(
                WorkflowRun.queue_name == self.queue_name,
                or_(and_(WorkflowRun.status == "RUNNING", WorkflowRun.lease_expires_at <= now),
                    and_(WorkflowRun.status == "INTERRUPTED", WorkflowRun.lease_owner.is_(None))),
            ).order_by(WorkflowRun.created_at).with_for_update(skip_locked=True).limit(limit))
            for run in runs:
                if run.cancellation_requested:
                    cancel_locked(db, run, now)
                else:
                    if run.status == "RUNNING":
                        interrupt_locked(db, run, now, "lease_expired")
                    if run.status != "FAILED":
                        change_run(db, run, "QUEUED", "workflow.resumed", now, reason="checkpoint_recovery")
                        emit(db, run, "workflow.queued", now)
                count += 1
        return count
