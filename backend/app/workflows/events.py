from backend.app.database.workflow_models import WorkflowEvent
from backend.app.workflows.states import transition


def emit(db, run, event_type: str, now, *, step=None, **data):
    """Caller MUST hold the run row lock; sequence and event commit together."""
    run.last_event_sequence += 1
    run.updated_at = now
    event = WorkflowEvent(
        run_id=run.id, step_id=step.id if step else None,
        sequence_number=run.last_event_sequence, event_type=event_type,
        created_at=now, event_data={"schema_version": 2, "status": run.status,
            **({"step_key": step.step_key, "step_status": step.status,
                "attempt_number": step.attempt_count if step.attempt_count and event_type in {"step.started", "step.completed", "step.failed", "step.retry_scheduled", "step.interrupted", "step.canceled"} else None,
                "duration_ms": step.duration_ms, "checkpoint_available": step.checkpoint_data is not None,
                "attempt_status": ("RUNNING" if event_type == "step.started" else "SUCCEEDED" if event_type == "step.completed" else "INTERRUPTED" if event_type == "step.interrupted" else "FAILED" if event_type in {"step.failed", "step.retry_scheduled"} else "CANCELED" if event_type == "step.canceled" else None)} if step else {}),
            **data},
    )
    db.add(event)
    db.info.setdefault("workflow_events", []).append((str(run.id), event_type))
    return event


def change_run(db, run, target, event_type, now, *, manual=False, **data):
    transition(run, target, manual=manual)
    emit(db, run, event_type, now, **data)


def change_step(db, run, step, target, event_type, now, *, manual=False, **data):
    transition(step, target, step=True, manual=manual)
    emit(db, run, event_type, now, step=step, **data)
