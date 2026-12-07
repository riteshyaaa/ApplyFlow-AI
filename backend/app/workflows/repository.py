import hashlib
import json
import logging
import uuid
from datetime import timedelta
from contextlib import contextmanager

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import sessionmaker

from backend.app.core.config import get_settings
from backend.app.database.connection import get_engine
from backend.app.database.models import AnonymousSession
from backend.app.database.workflow_models import StepAttempt, WorkflowEvent, WorkflowRun, WorkflowStep
from backend.app.reliability_lab.catalog import get_sample, get_scenario, is_reliability_sample, is_reliability_scenario
from backend.app.reliability_lab.schemas import ReliabilityRunPage, ReliabilityRunSummary
from backend.app.workflows.definitions import get_definition
from backend.app.workflows.events import change_run, change_step, emit
from backend.app.workflows.exceptions import WorkflowConflict, WorkflowRateLimited
from backend.app.workflows.schemas import AttemptView, EventPage, EventView, RunInput, RunPage, RunView, StepView, TestInjection
from backend.app.workflows.states import TERMINAL

logger = logging.getLogger("applyflow")


def database_now(db):
    return db.scalar(select(func.clock_timestamp()))


def release(run):
    run.lease_owner = None
    run.lease_expires_at = None


def ordered_steps(db, run_id):
    return list(db.scalars(select(WorkflowStep).where(WorkflowStep.run_id == run_id).order_by(WorkflowStep.step_order)))


def cancel_locked(db, run, now):
    """Cancellation serializes with checkpoints through the same run lock."""
    for step in ordered_steps(db, run.id):
        if step.status in {"PENDING", "RUNNING", "RETRYING"}:
            if step.status == "RUNNING":
                attempt = db.scalar(select(StepAttempt).where(StepAttempt.step_id == step.id, StepAttempt.attempt_number == step.attempt_count))
                attempt.status, attempt.completed_at = "CANCELED", now
                attempt.duration_ms = max(0, int((now - attempt.started_at).total_seconds() * 1000))
            step.completed_at = now
            change_step(db, run, step, "CANCELED", "step.canceled", now)
    change_run(db, run, "CANCELED", "workflow.canceled", now)
    run.completed_at, run.next_attempt_at = now, None
    run.lease_generation += 1
    release(run)


class WorkflowRepository:
    def __init__(self, factory=None, settings=None, queue_name=None):
        self.factory = factory or sessionmaker(get_engine(), expire_on_commit=False)
        self.settings = settings or get_settings()
        self.queue_name = queue_name or self.settings.workflow_queue

    @contextmanager
    def transaction(self):
        with self.factory() as db:
            with db.begin():
                yield db
            for run_id, event_type in db.info.get("workflow_events", []):
                logger.info("workflow_event", extra={"run_id": run_id, "event_type": event_type})

    def create(self, owner_id, payload: RunInput, *, injection: TestInjection | None = None, reliability_scenario: str | None = None):
        if injection is not None and not (self.settings.app_environment == "test" and self.settings.workflow_test_controls):
            raise ValueError("Failure injection requires explicitly enabled isolated test context")
        if reliability_scenario is not None:
            if injection is not None or payload.workflow_type != "deterministic_development":
                raise ValueError("Reliability scenarios are restricted to isolated deterministic sample runs")
            sample_id = getattr(payload.input_data, "sample_id", None)
            if not is_reliability_sample(sample_id) or not is_reliability_scenario(reliability_scenario):
                raise ValueError("Unsupported reliability sample or scenario")
        definition = get_definition(payload.workflow_type, payload.workflow_version)
        if injection and injection.step_key not in definition.steps:
            raise ValueError("Unknown injection step")
        canonical = payload.model_dump(mode="json", exclude={"idempotency_key"})
        config = payload.configuration.model_dump()
        reliability_config = None
        if reliability_scenario is not None:
            reliability_config = {
                "sample_id": payload.input_data.sample_id,
                "scenario_id": reliability_scenario,
            }
            config["reliability_lab"] = reliability_config
        if injection:
            config["_test_injection"] = injection.model_dump()
        fingerprint = hashlib.sha256(json.dumps({
            **canonical,
            "_test": injection.model_dump() if injection else None,
            "_reliability_lab": reliability_config,
        }, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        with self.transaction() as db:
            # Lock owner before insert so session deletion cannot race creation.
            owner = db.scalar(select(AnonymousSession).where(AnonymousSession.id == owner_id, AnonymousSession.expires_at > func.clock_timestamp()).with_for_update())
            if owner is None:
                raise WorkflowConflict("Session is no longer available")
            existing = db.scalar(select(WorkflowRun).where(WorkflowRun.owner_id == owner_id, WorkflowRun.idempotency_key == payload.idempotency_key))
            if existing:
                if existing.request_fingerprint != fingerprint:
                    raise WorkflowConflict("Idempotency key was already used for a different request")
                return RunView.model_validate(existing), False
            if reliability_config:
                active = db.scalar(
                    select(func.count()).select_from(WorkflowRun).where(
                        WorkflowRun.owner_id == owner_id,
                        WorkflowRun.workflow_type == "deterministic_development",
                        WorkflowRun.status.in_(("QUEUED", "RUNNING", "RETRYING", "WAITING_FOR_INPUT", "INTERRUPTED")),
                        WorkflowRun.configuration.op("?")("reliability_lab"),
                    )
                )
                if active:
                    raise WorkflowConflict("Finish, resume, or cancel the active reliability run before starting another.")
            if payload.workflow_type == "resume_analysis":
                from backend.app.processing.persistence import validate_creation
                validate_creation(db, owner_id, payload, self.settings)
            total = db.scalar(select(func.count()).select_from(WorkflowRun).where(WorkflowRun.owner_id == owner_id))
            if total >= self.settings.workflow_run_limit:
                raise WorkflowConflict("Session workflow limit reached")
            now, run_id = database_now(db), uuid.uuid4()
            recent = db.scalar(select(func.count()).select_from(WorkflowRun).where(WorkflowRun.owner_id == owner_id, WorkflowRun.created_at > now - timedelta(minutes=1)))
            if recent >= self.settings.workflow_creation_per_minute:
                raise WorkflowRateLimited()
            statement = insert(WorkflowRun).values(
                id=run_id, owner_id=owner_id, workflow_type=definition.workflow_type, workflow_version=definition.version,
                queue_name=self.queue_name, status="QUEUED", idempotency_key=payload.idempotency_key,
                request_fingerprint=fingerprint, input_data=payload.input_data.model_dump(mode="json"), configuration=config,
                created_at=now, updated_at=now, lease_generation=0, last_event_sequence=0, cancellation_requested=False,
            ).on_conflict_do_nothing(constraint="uq_af_run_owner_key").returning(WorkflowRun.id)
            created = db.scalar(statement)
            if created is None:
                existing = db.scalar(select(WorkflowRun).where(WorkflowRun.owner_id == owner_id, WorkflowRun.idempotency_key == payload.idempotency_key))
                if existing.request_fingerprint != fingerprint:
                    raise WorkflowConflict("Idempotency key was already used for a different request")
                return RunView.model_validate(existing), False
            run = db.get(WorkflowRun, run_id)
            if payload.workflow_type == "resume_analysis":
                from backend.app.database.processing_models import AnalysisJob
                db.add(AnalysisJob(run_id=run.id, resume_id=payload.input_data.resume_id, description=payload.input_data.job.description.strip(), source_url=payload.input_data.job.url))
            db.add_all([WorkflowStep(run_id=run_id, step_key=key, step_order=index) for index, key in enumerate(definition.steps)])
            emit(db, run, "workflow.created", now, adapter="deterministic-development-v1" if payload.workflow_type == "deterministic_development" else "resume-analysis-v1", provider_mode=payload.input_data.provider if payload.workflow_type == "resume_analysis" else "development")
            emit(db, run, "workflow.queued", now)
            db.flush()
            return RunView.model_validate(run), True

    @staticmethod
    def owned(db, owner_id, run_id, *, lock=False):
        query = select(WorkflowRun).where(WorkflowRun.id == run_id, WorkflowRun.owner_id == owner_id)
        run = db.scalar(query.with_for_update() if lock else query)
        if run is None:
            raise LookupError("Workflow not found")
        return run

    def get(self, owner_id, run_id):
        with self.transaction() as db:
            return RunView.model_validate(self.owned(db, owner_id, run_id))

    def list(self, owner_id, limit=20, offset=0, status=None):
        with self.transaction() as db:
            query = select(WorkflowRun).where(WorkflowRun.owner_id == owner_id)
            if status:
                query = query.where(WorkflowRun.status == status)
            total = db.scalar(select(func.count()).select_from(query.subquery()))
            rows = db.scalars(query.order_by(WorkflowRun.created_at.desc(), WorkflowRun.id).limit(limit).offset(offset))
            return RunPage(items=[RunView.model_validate(row) for row in rows], total=total, limit=limit, offset=offset)

    def steps(self, owner_id, run_id):
        with self.transaction() as db:
            self.owned(db, owner_id, run_id)
            result = []
            for row in ordered_steps(db, run_id):
                view = StepView.model_validate(row)
                view.attempts = [AttemptView.model_validate(a) for a in db.scalars(select(StepAttempt).where(StepAttempt.step_id == row.id).order_by(StepAttempt.attempt_number))]
                result.append(view)
            return result

    def history(self, owner_id, run_id, cursor=0, limit=50):
        with self.transaction() as db:
            self.owned(db, owner_id, run_id)
            rows = list(db.scalars(select(WorkflowEvent).where(WorkflowEvent.run_id == run_id, WorkflowEvent.sequence_number > cursor).order_by(WorkflowEvent.sequence_number).limit(limit + 1)))
            more, rows = len(rows) > limit, rows[:limit]
            return EventPage(items=[EventView.model_validate(row) for row in rows], has_more=more, next_cursor=rows[-1].sequence_number if rows else cursor)

    @staticmethod
    def _reliability_summary(row):
        metadata = row.configuration.get("reliability_lab")
        if (
            row.workflow_type != "deterministic_development"
            or not isinstance(metadata, dict)
            or not is_reliability_sample(metadata.get("sample_id"))
            or not is_reliability_scenario(metadata.get("scenario_id"))
        ):
            raise LookupError("Reliability run not found")
        sample = get_sample(metadata["sample_id"])
        scenario = get_scenario(metadata["scenario_id"])
        return ReliabilityRunSummary(
            run=RunView.model_validate(row),
            sample_id=sample.id,
            scenario_id=scenario.id,
            sample_title=sample.title,
            scenario_title=scenario.title,
        )

    def list_reliability_demos(self, owner_id, limit=10, offset=0):
        query = select(WorkflowRun).where(
            WorkflowRun.owner_id == owner_id,
            WorkflowRun.workflow_type == "deterministic_development",
            WorkflowRun.configuration.op("?")("reliability_lab"),
        )
        with self.transaction() as db:
            total = db.scalar(select(func.count()).select_from(query.subquery()))
            rows = db.scalars(
                query.order_by(WorkflowRun.created_at.desc(), WorkflowRun.id)
                .limit(limit)
                .offset(offset)
            )
            return ReliabilityRunPage(
                items=[self._reliability_summary(row) for row in rows],
                total=total,
                limit=limit,
                offset=offset,
            )

    def get_reliability_demo(self, owner_id, run_id):
        with self.transaction() as db:
            row = self.owned(db, owner_id, run_id)
            return self._reliability_summary(row)

    def cancel(self, owner_id, run_id):
        with self.transaction() as db:
            run = self.owned(db, owner_id, run_id, lock=True)
            if run.status in TERMINAL:
                raise WorkflowConflict("Workflow is already terminal")
            now = database_now(db)
            if not run.cancellation_requested:
                run.cancellation_requested = True
                emit(db, run, "workflow.cancellation_requested", now)
            if run.status != "RUNNING":
                cancel_locked(db, run, now)
            db.flush()
            return RunView.model_validate(run)

    def manual(self, owner_id, run_id, operation):
        with self.transaction() as db:
            run = self.owned(db, owner_id, run_id, lock=True)
            allowed = {"FAILED"} if operation == "retry" else {"INTERRUPTED", "WAITING_FOR_INPUT"}
            if run.status not in allowed:
                raise WorkflowConflict("Operation conflicts with the workflow state")
            if operation == "resume" and run.error_code == "JOB_INPUT_REQUIRED":
                raise WorkflowConflict("Provide the job description through provide-input before continuing")
            now = database_now(db)
            for step in ordered_steps(db, run_id):
                if step.status in {"FAILED", "SKIPPED"}:
                    change_step(db, run, step, "PENDING", "step.requeued", now, manual=True)
                    step.cycle_attempt_count = 0
                    step.error_code = step.error_message = None
            change_run(db, run, "QUEUED", "workflow.resumed", now, manual=True, reason=f"manual_{operation}")
            emit(db, run, "workflow.queued", now)
            run.completed_at = run.next_attempt_at = run.error_code = run.error_message = None
            run.lease_generation += 1
            release(run)
            db.flush()
            return RunView.model_validate(run)
