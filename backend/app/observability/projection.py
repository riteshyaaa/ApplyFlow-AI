import math
import re

from backend.app.observability.schemas import EventMetadata, ObservedEvent
from backend.app.workflows.definitions import get_definition
from backend.app.workflows.retries import MESSAGES
from backend.app.workflows.states import RUN_TRANSITIONS, STEP_TRANSITIONS

STEP_INFO = {
    "validate_input": ("Validate input", "Check durable inputs and processing settings."),
    "parse_resume": ("Parse resume", "Extract and validate source-grounded candidate evidence."),
    "retrieve_job": ("Retrieve job description", "Use pasted job text or safely retrieve a supported page."),
    "extract_requirements": ("Extract job requirements", "Structure and validate job requirements and evidence."),
    "analyze_compatibility": ("Analyze compatibility", "Calculate the deterministic evidence-coverage heuristic."),
    "generate_materials": ("Generate application materials", "Create only selected, review-required drafts."),
    "validate_results": ("Validate results", "Validate schemas, references and truthful output boundaries."),
    "persist_results": ("Persist results", "Atomically save the final result and completion."),
}


def integer(value):
    return value if isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= 10**12 else None


def project_event(row):
    """Explicit scalar allowlist; never serialize checkpoints or raw ORM objects."""
    data = row.event_data or {}
    if not isinstance(data, dict):
        data = {}
    kind = row.event_type if isinstance(row.event_type, str) and re.fullmatch(r"[a-z_]+\.[a-z_]+", row.event_type) else "event.unknown"
    code = data.get("error_code")
    code = code if isinstance(code, str) and code in MESSAGES else None
    delay = data.get("retry_delay_seconds", data.get("delay_seconds"))
    delay = delay if isinstance(delay, (int, float)) and math.isfinite(delay) and 0 <= delay <= 120 else None
    reason = data.get("reason")
    reason = reason if isinstance(reason, str) and reason in {"manual_retry", "manual_resume", "lease_expired", "worker_shutdown", "dependency_failed", "input_provided", "process_shutdown"} else None
    next_at = data.get("next_attempt_at")
    try:
        metadata = EventMetadata(error_code=code, delay_seconds=delay, reason=reason,
            retry_eligible=data.get("retry_eligible") if isinstance(data.get("retry_eligible"), bool) else None,
            next_attempt_at=next_at if isinstance(next_at, str) else None)
    except ValueError:
        metadata = EventMetadata(error_code=code, delay_seconds=delay, reason=reason)
    return ObservedEvent(
        schema_version=2 if data.get("schema_version") == 2 else 1,
        run_id=row.run_id, sequence_number=row.sequence_number, event_type=kind,
        step_key=data.get("step_key") if isinstance(data.get("step_key"), str) and data.get("step_key") in STEP_INFO else None,
        attempt_number=integer(data.get("attempt_number", data.get("attempt"))),
        workflow_status=data.get("status") if isinstance(data.get("status"), str) and data.get("status") in RUN_TRANSITIONS else "UNKNOWN",
        step_status=data.get("step_status") if isinstance(data.get("step_status"), str) and data.get("step_status") in STEP_TRANSITIONS else None,
        attempt_status=data.get("attempt_status") if isinstance(data.get("attempt_status"), str) and data.get("attempt_status") in {"RUNNING", "SUCCEEDED", "FAILED", "CANCELED", "INTERRUPTED"} else None,
        duration_ms=integer(data.get("duration_ms")),
        checkpoint_available=data.get("checkpoint_available") if isinstance(data.get("checkpoint_available"), bool) else None,
        created_at=row.created_at,
        description=(kind.replace(".", ": ").replace("_", " ").capitalize() + (f" — {MESSAGES[code]}" if code else "")),
        metadata=metadata,
    )


def definition_for(run, steps):
    from backend.app.observability.schemas import StepDefinitionView
    try:
        definition = get_definition(run.workflow_type, run.workflow_version)
        if tuple(s.step_key for s in steps) != definition.steps:
            raise ValueError()
        return True, [StepDefinitionView(step_key=key, title=STEP_INFO[key][0],
            purpose=("Synthetic development fixture; not resume or AI processing." if run.workflow_type == "deterministic_development" else STEP_INFO[key][1]),
            dependencies=list(definition.steps[:index][-1:])) for index, key in enumerate(definition.steps)]
    except ValueError:
        return False, [StepDefinitionView(step_key=s.step_key, title="Stored step", purpose="Unsupported historical definition; dependencies unknown.", dependencies=[]) for s in steps]


def safe_outputs(step):
    if not isinstance(step.checkpoint_data, dict):
        return {}
    if step.checkpoint_data.get("adapter") == "deterministic-development-v1":
        return {"checkpoint_saved": True, "synthetic_marker": integer(step.checkpoint_data.get("marker"))}
    data = step.checkpoint_data.get("data", {})
    result = {"checkpoint_saved": True}
    if not isinstance(data, dict):
        return result
    if step.step_key == "parse_resume":
        profile = data.get("profile", {})
        for key in ("skills", "experience", "education", "projects", "evidence"):
            if isinstance(profile.get(key), list):
                result[f"{key}_count"] = len(profile[key])
    elif step.step_key == "extract_requirements":
        result["requirements_count"] = len(data.get("job", {}).get("requirements", []))
    elif step.step_key == "analyze_compatibility":
        value = data.get("compatibility", {})
        result["compatibility_score"] = value.get("overall_score")
        for key in ("matched_requirements", "unverified_requirements", "partially_matched_requirements"):
            result[f"{key}_count"] = len(value.get(key, []))
    elif step.step_key == "generate_materials":
        result["materials_count"] = len(data.get("bundle", {}).get("materials", []))
    elif step.step_key in {"validate_input", "validate_results", "persist_results"}:
        result["validated"] = data.get("validated") is True
    elif step.step_key == "retrieve_job":
        result["job_characters"] = len(data.get("description", ""))
    return result
