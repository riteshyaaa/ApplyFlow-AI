import random

from pydantic import ValidationError
from sqlalchemy.exc import InterfaceError, OperationalError

from backend.app.workflows.exceptions import CheckpointCommitError, StepFailure
from backend.app.workflows.schemas import RetryPolicy

MESSAGES = {
    "TEMPORARY_TIMEOUT": "The development adapter timed out temporarily.",
    "RATE_LIMITED": "The development adapter requested a delayed retry.",
    "PROVIDER_UNAVAILABLE": "The processing service is temporarily unavailable.",
    "STEP_TIMEOUT": "The step exceeded its configured execution timeout.",
    "PERMANENT_PROCESSING_ERROR": "The development adapter reported a permanent processing failure.",
    "INVALID_STRUCTURED_OUTPUT": "Processing returned an invalid structured result.",
    "CHECKPOINT_WRITE_FAILED": "The checkpoint transaction did not commit; the output was not marked successful.",
    "WAITING_FOR_INPUT": "Processing requires an explicit resume.",
    "PROCESSING_FAILED": "Processing failed. Review the configuration before retrying.",
    "PERMANENT_CONFIGURATION_ERROR": "The persisted workflow definition or checkpoint is unsupported. Resolve the configuration before manual recovery.",
    "RETRY_AFTER_EXCEEDS_POLICY": "The requested retry delay exceeds the configured maximum. Retry manually only after the service is ready.",
    "WORKER_INTERRUPTED": "Execution ownership was interrupted; completed checkpoints were preserved.",
    "RETRY_BUDGET_EXHAUSTED": "Interrupted attempts exhausted the automatic attempt budget. Resolve the interruption before manual retry.",
    "JOB_INPUT_REQUIRED": "The public job page could not be retrieved safely. Paste the job description to continue; resume checkpoints are preserved.",
    "AI_UNAVAILABLE": "Live AI is not configured. Choose an explicitly labeled deterministic test run instead.",
    "AI_TEMPORARY_FAILURE": "The AI service is temporarily unavailable or timed out.",
    "AI_RATE_LIMITED": "The AI service requested a delayed retry.",
    "AI_REJECTED": "The AI service rejected the request. Verify provider configuration before retrying.",
    "AI_INVALID_OUTPUT": "Structured AI output or its evidence failed validation. Earlier checkpoints were preserved.",
    "AI_BUDGET_EXHAUSTED": "The persisted AI-call budget was exhausted. Create a new run only after reviewing provider usage.",
}


def classify(error: Exception) -> StepFailure:
    if isinstance(error, StepFailure):
        if error.code in MESSAGES:
            return error
        return StepFailure("PROCESSING_FAILED")
    if isinstance(error, (TimeoutError, ConnectionError, OperationalError, InterfaceError)):
        return StepFailure("STEP_TIMEOUT" if isinstance(error, TimeoutError) else "PROVIDER_UNAVAILABLE", retryable=True)
    if isinstance(error, ValidationError):
        return StepFailure("INVALID_STRUCTURED_OUTPUT")
    if isinstance(error, CheckpointCommitError):
        return StepFailure("CHECKPOINT_WRITE_FAILED", retryable=True)
    return StepFailure("PROCESSING_FAILED")


def retry_delay(policy: RetryPolicy, cycle_attempt: int, retry_after: float | None = None, *, jitter=None) -> float:
    if retry_after is not None and retry_after > policy.max_retry_delay_seconds:
        raise ValueError("Retry-After exceeds the configured automatic delay budget")
    sample = random.random() if jitter is None else jitter
    base = min(policy.max_retry_delay_seconds, policy.backoff_base_seconds * 2 ** min(max(cycle_attempt - 1, 0), 16))
    delay = base * (0.5 + 0.5 * sample)
    if retry_after is not None:
        delay = max(delay, max(0, retry_after))
    return min(policy.max_retry_delay_seconds, delay)
