import hashlib
from uuid import UUID

from sqlalchemy import func, select

from backend.app.database.models import AnonymousSession
from backend.app.database.processing_models import AnalysisJob, AnalysisResultRecord, GeneratedMaterial, ProviderCall, ResumeRecord
from backend.app.database.workflow_models import WorkflowRun, WorkflowStep
from backend.app.processing.schemas import AnalysisInput, AnalysisResults, Material, ProvideInput
from backend.app.workflows.events import change_run, change_step, emit
from backend.app.workflows.exceptions import OwnershipLost, StepFailure, WorkflowConflict
from backend.app.workflows.leases import Lease, owned_lease
from backend.app.workflows.repository import database_now, ordered_steps, release
from backend.app.workflows.schemas import RunView


def source_data(db, run):
    job = db.scalar(select(AnalysisJob).where(AnalysisJob.run_id == run.id))
    resume = db.scalar(select(ResumeRecord).where(ResumeRecord.id == job.resume_id, ResumeRecord.owner_id == run.owner_id)) if job else None
    if resume is None:
        raise ValueError("Durable resume input is no longer available")
    return {"resume_text": resume.extracted_text, "source_type": resume.source_type, "job_description": job.description}


def persist_result(db, run, context):
    dependencies = context.dependencies
    db.add(AnalysisResultRecord(
        run_id=run.id, provider_mode=context.input_data.provider,
        profile=dependencies["parse_resume"]["data"]["profile"],
        requirements=dependencies["extract_requirements"]["data"]["job"],
        compatibility=dependencies["analyze_compatibility"]["data"]["compatibility"],
    ))
    for item in dependencies["generate_materials"]["data"]["bundle"]["materials"]:
        material = Material.model_validate(item)
        db.add(GeneratedMaterial(
            run_id=run.id, material_type=material.material_type, content=material.content,
            evidence_ids=material.evidence_ids, claims=[c.model_dump() for c in material.claims],
            warnings=material.user_review_warnings, requires_user_input=material.requires_user_input,
            generation_metadata=material.generation_metadata,
        ))
    run.final_result = {"kind": "resume_analysis", "schema_version": 1, "provider_mode": context.input_data.provider, "result_available": True}


def context_lease(context):
    return Lease(context.run_id, context.worker_id, context.lease_generation)


class ProcessingOperations:
    def reserve_ai_call(self, context, operation):
        with self.transaction() as db:
            run, now = owned_lease(db, context_lease(context))
            count = db.scalar(select(func.count()).select_from(ProviderCall).where(ProviderCall.run_id == run.id))
            if count >= self.settings.max_ai_calls_per_run:
                raise StepFailure("AI_BUDGET_EXHAUSTED")
            record = ProviderCall(run_id=run.id, operation=operation, provider="openai", model=self.settings.ai_model, attempt_number=context.attempt_number, created_at=now)
            db.add(record)
            db.flush()
            emit(db, run, "provider.requested", now, provider="openai", operation=operation, attempt=context.attempt_number)
            return record.id

    def finish_ai_call(self, context, record_id, error_code, duration_ms, usage):
        with self.transaction() as db:
            run, now = owned_lease(db, context_lease(context))
            record = db.get(ProviderCall, record_id)
            if record is None or record.run_id != run.id:
                raise OwnershipLost()
            record.status = "FAILED" if error_code else "SUCCEEDED"
            record.error_code, record.duration_ms, record.token_usage = error_code, duration_ms, usage
            emit(db, run, "provider.completed" if not error_code else "provider.failed", now, provider="openai", operation=record.operation, attempt=context.attempt_number, duration_ms=duration_ms, token_usage=usage, error_code=error_code)

    def results(self, owner_id, run_id):
        with self.transaction() as db:
            run = self.owned(db, owner_id, run_id)
            result = db.get(AnalysisResultRecord, run.id)
            if result is None or run.status != "COMPLETED":
                raise WorkflowConflict("Results are not available for this run")
            materials = list(db.scalars(select(GeneratedMaterial).where(GeneratedMaterial.run_id == run_id).order_by(GeneratedMaterial.material_type)))
            calls = list(db.scalars(select(ProviderCall).where(ProviderCall.run_id == run_id).order_by(ProviderCall.created_at)))
            return AnalysisResults(
                run_id=run.id, provider_mode=result.provider_mode, profile=result.profile, job=result.requirements,
                compatibility=result.compatibility,
                materials=[Material(material_type=m.material_type, content=m.content, evidence_ids=m.evidence_ids, claims=m.claims, user_review_warnings=m.warnings, requires_user_input=m.requires_user_input, generation_metadata=m.generation_metadata) for m in materials],
                provider_usage=[{"provider": c.provider, "model": c.model, "operation": c.operation, "attempt": c.attempt_number, "status": c.status, "duration_ms": c.duration_ms, "token_usage": c.token_usage, "error_code": c.error_code} for c in calls],
            )

    def provide_input(self, owner_id, run_id, payload: ProvideInput):
        fingerprint = hashlib.sha256(payload.description.strip().encode()).hexdigest()
        with self.transaction() as db:
            run = self.owned(db, owner_id, run_id, lock=True)
            job = db.scalar(select(AnalysisJob).where(AnalysisJob.run_id == run.id))
            if job is None:
                raise WorkflowConflict("This workflow does not accept job input")
            if job.continuation_key == payload.idempotency_key:
                if job.continuation_fingerprint != fingerprint:
                    raise WorkflowConflict("Continuation key was used for different text")
                return RunView.model_validate(run)
            if run.status != "WAITING_FOR_INPUT" or run.error_code != "JOB_INPUT_REQUIRED":
                raise WorkflowConflict("Job input is not currently required")
            steps = ordered_steps(db, run.id)
            if any(s.status == "SUCCEEDED" and s.step_order >= 2 for s in steps):
                raise WorkflowConflict("Cannot replace input used by completed dependent checkpoints")
            if len(payload.description) > self.settings.max_job_characters:
                raise WorkflowConflict("Job description exceeds the configured limit")
            now = database_now(db)
            job.description, job.continuation_key, job.continuation_fingerprint = payload.description.strip(), payload.idempotency_key, fingerprint
            # Preserve original creation fingerprint: continuation is a separate,
            # auditable operation and must not alter creation idempotency.
            for step in steps:
                if step.status in {"FAILED", "SKIPPED"}:
                    change_step(db, run, step, "PENDING", "step.requeued", now, manual=True)
                    step.cycle_attempt_count = 0
                    step.error_code = step.error_message = None
            change_run(db, run, "QUEUED", "workflow.input_provided", now, manual=True, input_kind="job_description")
            emit(db, run, "workflow.queued", now)
            run.error_code = run.error_message = run.completed_at = run.next_attempt_at = None
            run.lease_generation += 1
            release(run)
            db.flush()
            return RunView.model_validate(run)


def validate_creation(db, owner_id, payload, settings):
    if len(payload.input_data.screening_questions) > settings.max_screening_questions:
        raise WorkflowConflict("Too many screening questions for this server")
    from backend.app.processing.jobs import validate_job_url
    from backend.app.processing.providers import live_available
    inputs = payload.input_data
    resume = db.scalar(select(ResumeRecord).where(ResumeRecord.id == inputs.resume_id, ResumeRecord.owner_id == owner_id))
    if resume is None:
        raise LookupError("Resume not found")
    if inputs.provider == "openai" and not live_available(settings):
        raise WorkflowConflict("Live AI is unavailable. Explicitly choose deterministic_test or configure the provider.")
    if inputs.job.url and not inputs.job.description.strip():
        validate_job_url(inputs.job.url)
    if len(inputs.job.description) > settings.max_job_characters:
        raise WorkflowConflict("Job description exceeds the configured limit")
    concurrent = db.scalar(select(func.count()).select_from(WorkflowRun).where(
        WorkflowRun.owner_id == owner_id, WorkflowRun.workflow_type == "resume_analysis",
        WorkflowRun.status.in_(["QUEUED", "RUNNING", "RETRYING", "WAITING_FOR_INPUT", "INTERRUPTED"])))
    if concurrent >= settings.max_concurrent_analyses:
        raise WorkflowConflict("Concurrent analysis limit reached. Finish or cancel an existing analysis.")
