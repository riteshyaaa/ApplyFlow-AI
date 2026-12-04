"""All persisted run/step state changes must use these transition validators."""
from enum import StrEnum


class RunState(StrEnum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    RETRYING = "RETRYING"
    WAITING_FOR_INPUT = "WAITING_FOR_INPUT"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELED = "CANCELED"
    INTERRUPTED = "INTERRUPTED"


RUN_TRANSITIONS = {
    "QUEUED": {"RUNNING", "CANCELED"},
    "RUNNING": {"RETRYING", "WAITING_FOR_INPUT", "COMPLETED", "FAILED", "CANCELED", "INTERRUPTED"},
    "RETRYING": {"RUNNING", "CANCELED", "FAILED"},
    "WAITING_FOR_INPUT": {"QUEUED", "CANCELED"},
    "FAILED": {"QUEUED"},
    "INTERRUPTED": {"QUEUED", "CANCELED", "FAILED"},
    "COMPLETED": set(), "CANCELED": set(),
}
STEP_TRANSITIONS = {
    "PENDING": {"RUNNING", "SKIPPED", "CANCELED"},
    "RUNNING": {"SUCCEEDED", "RETRYING", "FAILED", "CANCELED"},
    "RETRYING": {"RUNNING", "FAILED", "CANCELED"},
    "FAILED": {"PENDING"}, "SKIPPED": {"PENDING"},
    "SUCCEEDED": set(), "CANCELED": set(),
}
TERMINAL = {"COMPLETED", "FAILED", "CANCELED"}


class InvalidTransition(ValueError):
    pass


def validate_transition(current: str, target: str, *, step: bool = False, manual: bool = False):
    table = STEP_TRANSITIONS if step else RUN_TRANSITIONS
    if target not in table.get(current, set()):
        raise InvalidTransition(f"Illegal {'step' if step else 'run'} transition: {current} -> {target}")
    if ((not step and current in {"FAILED", "WAITING_FOR_INPUT"}) or (step and current in {"FAILED", "SKIPPED"})) and not manual:
        raise InvalidTransition("This transition requires explicit owner recovery")


def transition(entity, target: str, *, step: bool = False, manual: bool = False):
    validate_transition(entity.status, target, step=step, manual=manual)
    entity.status = target
