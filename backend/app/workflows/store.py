from backend.app.workflows.checkpoints import CheckpointOperations
from backend.app.workflows.leases import LeaseOperations
from backend.app.workflows.repository import WorkflowRepository


class WorkflowStore(CheckpointOperations, LeaseOperations, WorkflowRepository):
    """Short-lived transactional persistence API, independent of HTTP/adapter IO."""
