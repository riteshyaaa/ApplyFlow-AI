from datetime import timedelta

from sqlalchemy import select

from backend.app.database.workflow_models import StepAttempt, WorkflowStep
from backend.app.reliability_lab.catalog import get_scenario, is_reliability_sample
from backend.app.workflows.definitions import get_definition
from backend.app.workflows.events import change_run, change_step, emit
from backend.app.workflows.exceptions import CheckpointCommitError, OwnershipLost, StepFailure
from backend.app.workflows.leases import owned_lease
from backend.app.workflows.repository import ordered_steps, release
from backend.app.workflows.retries import MESSAGES, retry_delay
from backend.app.workflows.schemas import (
    ExecutionContext,
    RetryPolicy,
    StepResult,
    TestInjection,
    retry_policy_from_configuration,
)


def active_step(db, run, context):
    step = db.get(WorkflowStep, context.step_id)
    if step is None or step.run_id != run.id or step.status != "RUNNING" or step.attempt_count != context.attempt_number:
        raise OwnershipLost()
    attempt = db.scalar(select(StepAttempt).where(StepAttempt.step_id == step.id, StepAttempt.attempt_number == step.attempt_count))
    if attempt is None or attempt.status != "RUNNING":
        raise OwnershipLost()
    return step, attempt


class CheckpointOperations:
    def start_step(self, lease):
        with self.transaction() as db:
            run, now = owned_lease(db, lease)
            definition = get_definition(run.workflow_type, run.workflow_version)
            steps = ordered_steps(db, run.id)
            if tuple(s.step_key for s in steps) != definition.steps:
                raise ValueError("Workflow definition does not match persisted steps")
            dependencies = {}
            for step in steps:
                if step.status == "SUCCEEDED":
                    from backend.app.processing.validation import validate_saved_checkpoint
                    result = validate_saved_checkpoint(run.workflow_type, step.step_key, step.checkpoint_data)
                    if result.step_key != step.step_key or (run.workflow_type == "deterministic_development" and result.marker != step.step_order + 1):
                        raise ValueError("Invalid persisted checkpoint")
                    dependencies[step.step_key] = result.model_dump()
                    continue
                if step.status not in {"PENDING", "RETRYING"}:
                    raise OwnershipLost()
                step.attempt_count += 1
                step.cycle_attempt_count += 1
                step.started_at, step.completed_at, step.duration_ms = now, None, None
                step.error_code = step.error_message = None
                step.input_summary = f"{'Synthetic fixture' if run.workflow_type == 'deterministic_development' else 'Private analysis input (content excluded)'}; {len(dependencies)} persisted dependencies."
                change_step(db, run, step, "RUNNING", "step.started", now, attempt=step.attempt_count)
                db.add(StepAttempt(step_id=step.id, attempt_number=step.attempt_count, status="RUNNING", started_at=now))
                injection = run.configuration.get("_test_injection")
                if injection and not (self.settings.app_environment == "test" and self.settings.workflow_test_controls):
                    raise ValueError("Test controls are disabled")
                reliability_metadata = run.configuration.get("reliability_lab")
                reliability_scenario = None
                if reliability_metadata is not None:
                    if (
                        run.workflow_type != "deterministic_development"
                        or not isinstance(reliability_metadata, dict)
                        or reliability_metadata.get("sample_id") != run.input_data.get("sample_id")
                        or not is_reliability_sample(reliability_metadata.get("sample_id"))
                    ):
                        raise ValueError("Unsupported reliability run configuration")
                    reliability_scenario = get_scenario(reliability_metadata.get("scenario_id")).id
                return ExecutionContext(
                    run_id=run.id, step_id=step.id, step_key=step.step_key, step_order=step.step_order,
                    attempt_number=step.attempt_count, cycle_attempt=step.cycle_attempt_count,
                    input_data=run.input_data, dependencies=dependencies,
                    policy=retry_policy_from_configuration(run.configuration),
                    injection=TestInjection.model_validate(injection) if injection else None,
                    reliability_scenario=reliability_scenario,
                    workflow_type=run.workflow_type, workflow_version=run.workflow_version,
                    worker_id=lease.worker_id, lease_generation=lease.generation,
                    source_data=self.processing_source(db, run),
                )
            raise OwnershipLost()  # Last step and final state always commit together.

    def complete_step(self, lease, context, result: StepResult, duration_ms: int):
        if context.workflow_type == "resume_analysis":
            from backend.app.processing.validation import validate_checkpoint
            result = validate_checkpoint(context, result)
        else:
            result = StepResult.model_validate(result)
            if result.step_key != context.step_key or result.marker != context.step_order + 1 or result.dependency_markers != [v["marker"] for v in context.dependencies.values()]:
                raise StepFailure("INVALID_STRUCTURED_OUTPUT")
        with self.transaction() as db:
            run, now = owned_lease(db, lease)
            step, attempt = active_step(db, run, context)
            step.checkpoint_data = result.model_dump()
            step.output_summary = "Validated deterministic development checkpoint; no candidate analysis." if context.workflow_type == "deterministic_development" else "Validated private analysis checkpoint; content excluded from events."
            step.duration_ms, step.completed_at = max(0, duration_ms), now
            attempt.status, attempt.completed_at, attempt.duration_ms = "SUCCEEDED", now, step.duration_ms
            change_step(db, run, step, "SUCCEEDED", "step.completed", now, attempt=step.attempt_count, duration_ms=step.duration_ms)
            if context.step_key == get_definition(run.workflow_type, run.workflow_version).steps[-1]:
                if context.workflow_type == "resume_analysis":
                    from backend.app.processing.persistence import persist_result
                    persist_result(db, run, context)
                else:
                    run.final_result = {"adapter": result.adapter, "completed_steps": 8, "kind": "synthetic_engine_verification"}
                run.completed_at, run.error_code, run.error_message = now, None, None
                change_run(db, run, "COMPLETED", "workflow.completed", now)
                release(run)
            db.flush()
            if context.injection and context.injection.scenario == "checkpoint_failure" and context.injection.step_key == context.step_key and context.attempt_number == 1:
                raise CheckpointCommitError()
        return context.step_key == "persist_results"

    def fail_step(self, lease, context, error: StepFailure, duration_ms):
        if error.retryable and error.retry_after is not None and error.retry_after > context.policy.max_retry_delay_seconds:
            error = StepFailure("RETRY_AFTER_EXCEEDS_POLICY")
        with self.transaction() as db:
            run, now = owned_lease(db, lease)
            step, attempt = active_step(db, run, context)
            message = MESSAGES.get(error.code, MESSAGES["PROCESSING_FAILED"])
            step.error_code, step.error_message = error.code, message
            step.completed_at, step.duration_ms = now, max(0, duration_ms)
            attempt.status, attempt.completed_at, attempt.duration_ms = "FAILED", now, step.duration_ms
            attempt.error_code, attempt.error_message = error.code, message
            run.error_code, run.error_message = error.code, message
            if error.retryable and step.cycle_attempt_count < context.policy.max_attempts:
                delay = retry_delay(context.policy, step.cycle_attempt_count, error.retry_after)
                run.next_attempt_at = now + timedelta(seconds=delay)
                change_step(db, run, step, "RETRYING", "step.failed", now, error_code=error.code, message=message, attempt=step.attempt_count, duration_ms=step.duration_ms, retry_eligible=True)
                change_run(db, run, "RETRYING", "workflow.retry_scheduled", now)
                emit(db, run, "step.retry_scheduled", now, step=step, attempt=step.attempt_count, error_code=error.code, message=message, retry_eligible=True, retry_delay_seconds=delay, next_attempt_at=run.next_attempt_at.isoformat())
            else:
                change_step(db, run, step, "FAILED", "step.failed", now, error_code=error.code, message=message, attempt=step.attempt_count, duration_ms=step.duration_ms, retry_eligible=False)
                if error.code in {"WAITING_FOR_INPUT", "JOB_INPUT_REQUIRED"}:
                    change_run(db, run, "WAITING_FOR_INPUT", "workflow.waiting_for_input", now)
                else:
                    for later in ordered_steps(db, run.id):
                        if later.step_order > step.step_order and later.status == "PENDING":
                            change_step(db, run, later, "SKIPPED", "step.skipped", now, reason="dependency_failed")
                    change_run(db, run, "FAILED", "workflow.failed", now, error_code=error.code, message=message)
                    run.completed_at = now
            release(run)

    def processing_source(self, db, run):
        if run.workflow_type == "resume_analysis":
            from backend.app.processing.persistence import source_data
            return source_data(db, run)
        return {}

    def fail_configuration(self, lease):
        with self.transaction() as db:
            run, now = owned_lease(db, lease)
            run.error_code = "PERMANENT_CONFIGURATION_ERROR"
            run.error_message = MESSAGES[run.error_code]
            for step in ordered_steps(db, run.id):
                if step.status in {"PENDING", "RETRYING"}:
                    # A retrying step must fail rather than silently skip.
                    target = "FAILED" if step.status == "RETRYING" else "SKIPPED"
                    change_step(db, run, step, target, "step.failed" if target == "FAILED" else "step.skipped", now, reason="unsupported_persisted_configuration")
            run.completed_at = now
            change_run(db, run, "FAILED", "workflow.failed", now, error_code=run.error_code, message=run.error_message)
            release(run)
