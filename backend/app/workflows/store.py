from backend.app.workflows.checkpoints import CheckpointOperations
from backend.app.workflows.leases import LeaseOperations
from backend.app.workflows.repository import WorkflowRepository
from backend.app.processing.persistence import ProcessingOperations
from backend.app.observability.store import ObservationOperations


class WorkflowStore(ObservationOperations, ProcessingOperations, CheckpointOperations, LeaseOperations, WorkflowRepository):
    """Short-lived transactional persistence API, independent of HTTP/adapter IO."""
