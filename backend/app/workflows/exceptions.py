class OwnershipLost(Exception):
    """Lease expired, ownership changed, or owner/run deleted."""


class CancellationRequested(Exception):
    pass


class WorkflowConflict(Exception):
    pass


class WorkflowRateLimited(Exception):
    pass


class StepFailure(Exception):
    def __init__(self, code: str, *, retryable: bool = False, retry_after: float | None = None):
        self.code = code
        self.retryable = retryable
        self.retry_after = retry_after
        super().__init__(code)


class CheckpointCommitError(Exception):
    """Test-controlled transaction abort before commit, never database damage."""
