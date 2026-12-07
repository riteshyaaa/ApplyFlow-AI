import asyncio
from typing import Protocol

from backend.app.workflows.exceptions import StepFailure
from backend.app.workflows.schemas import ExecutionContext, StepResult


class ProcessingAdapter(Protocol):
    async def execute(self, context: ExecutionContext) -> StepResult: ...


class DeterministicDevelopmentAdapter:
    """Synthetic markers only: does NOT parse resumes, score candidates or call AI."""

    async def execute(self, context: ExecutionContext) -> StepResult:
        if context.reliability_scenario and context.step_key == "generate_materials":
            scenario = context.reliability_scenario
            if scenario == "timeout_retry" and context.attempt_number == 1:
                # The route chooses a short persisted step timeout; this fixed
                # delay exercises the engine's real timeout and retry handling.
                await asyncio.sleep(0.6)
            elif scenario == "rate_limit_retry" and context.attempt_number == 1:
                raise StepFailure("RATE_LIMITED", retryable=True, retry_after=0.05)
            elif scenario == "manual_retry" and context.attempt_number == 1:
                raise StepFailure("PERMANENT_PROCESSING_ERROR")
            elif scenario == "pause_resume" and context.attempt_number == 1:
                raise StepFailure("WAITING_FOR_INPUT")
            elif scenario == "cancel_running_step" and context.attempt_number == 1:
                # Fixed and bounded; the browser uses the normal cancel path.
                await asyncio.sleep(6)

        injection = context.injection
        if injection and injection.step_key == context.step_key:
            mode = injection.scenario
            if mode == "timeout_once" and context.attempt_number == 1:
                raise StepFailure("TEMPORARY_TIMEOUT", retryable=True)
            if mode == "rate_limit_once" and context.attempt_number == 1:
                raise StepFailure("RATE_LIMITED", retryable=True, retry_after=0.05)
            if mode == "transient_always":
                raise StepFailure("PROVIDER_UNAVAILABLE", retryable=True)
            if mode == "permanent":
                raise StepFailure("PERMANENT_PROCESSING_ERROR")
            if mode == "wait_for_input" and context.attempt_number == 1:
                raise StepFailure("WAITING_FOR_INPUT")
            if mode == "invalid_output":
                return StepResult.model_validate({"invalid": "synthetic fixture"})
            if mode in {"step_timeout", "delay"}:
                await asyncio.sleep(injection.delay_seconds)
        await asyncio.sleep(0.005)  # Cooperative yield, not fabricated progress/duration.
        return StepResult(
            adapter="deterministic-development-v1",
            step_key=context.step_key,
            marker=context.step_order + 1,
            dependency_markers=[value["marker"] for value in context.dependencies.values()],
        )
