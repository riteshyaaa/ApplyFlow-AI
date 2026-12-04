import pytest

from backend.app.workflows.exceptions import CheckpointCommitError, StepFailure
from backend.app.workflows.retries import classify, retry_delay
from backend.app.workflows.schemas import RetryPolicy, RunInput
from backend.app.workflows.states import InvalidTransition, RUN_TRANSITIONS, STEP_TRANSITIONS, validate_transition


@pytest.mark.parametrize("table,step", [(RUN_TRANSITIONS, False), (STEP_TRANSITIONS, True)])
def test_complete_transition_matrix(table, step):
    for source in table:
        for target in table:
            if target in table[source]:
                validate_transition(source, target, step=step, manual=True)
            else:
                with pytest.raises(InvalidTransition):
                    validate_transition(source, target, step=step, manual=True)


@pytest.mark.parametrize("source,target,step", [
    ("FAILED", "QUEUED", False), ("WAITING_FOR_INPUT", "QUEUED", False),
    ("FAILED", "PENDING", True), ("SKIPPED", "PENDING", True),
])
def test_recovery_requires_explicit_owner_action(source, target, step):
    with pytest.raises(InvalidTransition):
        validate_transition(source, target, step=step)


@pytest.mark.parametrize("error,code,retryable", [
    (TimeoutError("private"), "STEP_TIMEOUT", True),
    (ConnectionError("private"), "PROVIDER_UNAVAILABLE", True),
    (CheckpointCommitError(), "CHECKPOINT_WRITE_FAILED", True),
    (ValueError("private"), "PROCESSING_FAILED", False),
    (StepFailure("untrusted exception text", retryable=True), "PROCESSING_FAILED", False),
    (StepFailure("PERMANENT_PROCESSING_ERROR"), "PERMANENT_PROCESSING_ERROR", False),
])
def test_retry_classification_sanitizes(error, code, retryable):
    result = classify(error)
    assert result.code == code
    assert result.retryable == retryable


def test_backoff_jitter_cap_and_retry_after():
    policy = RetryPolicy(backoff_base_seconds=1, max_retry_delay_seconds=5)
    assert retry_delay(policy, 1, jitter=1) == 1
    assert retry_delay(policy, 2, jitter=1) == 2
    assert retry_delay(policy, 3, jitter=0) == 2
    assert retry_delay(policy, 100, jitter=1) == 5
    assert retry_delay(policy, 1, retry_after=4, jitter=0) == 4
    with pytest.raises(ValueError):
        retry_delay(policy, 1, retry_after=900, jitter=0)


@pytest.mark.parametrize("payload", [
    {"failure": "permanent"}, {"owner_id": "someone"},
    {"configuration": {"_test_injection": {"scenario": "permanent"}}},
    {"input_data": {"resume_text": "private"}}, {"workflow_type": "arbitrary-code"},
])
def test_public_input_rejects_injection_owners_and_documents(payload):
    with pytest.raises(ValueError):
        RunInput(idempotency_key="validation-test-key", **payload)
