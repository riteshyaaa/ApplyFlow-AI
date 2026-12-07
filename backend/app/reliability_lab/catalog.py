from backend.app.reliability_lab.schemas import (
    ReliabilityCatalog,
    ReliabilitySample,
    ReliabilitySampleId,
    ReliabilityScenario,
    ReliabilityScenarioId,
)


_SAMPLES = {
    "analyst-sample-v1": ReliabilitySample(
        id="analyst-sample-v1",
        title="Fictional data analyst",
        role_title="Operations Analyst",
        company="Northstar Metrics (fictional)",
        resume_excerpt=(
            "Fictional sample profile: an analyst who built weekly SQL reports, "
            "documented data-quality checks, and coordinated with operations teams."
        ),
        job_brief=(
            "Fictional sample role: maintain reporting, investigate data-quality "
            "issues, and explain operational trends to partner teams."
        ),
        disclaimer="Illustrative text only; it is not parsed or scored by the lab.",
    ),
    "designer-sample-v1": ReliabilitySample(
        id="designer-sample-v1",
        title="Fictional product designer",
        role_title="Product Designer",
        company="Cedar Studio (fictional)",
        resume_excerpt=(
            "Fictional sample profile: a designer who ran usability sessions, "
            "maintained accessible component patterns, and worked with engineers."
        ),
        job_brief=(
            "Fictional sample role: improve onboarding, validate interaction "
            "designs, and collaborate on accessible product experiences."
        ),
        disclaimer="Illustrative text only; it is not parsed or scored by the lab.",
    ),
}

_SCENARIOS = {
    "timeout_retry": ReliabilityScenario(
        id="timeout_retry",
        title="Timeout, then automatic retry",
        summary="One bounded adapter step exceeds its short timeout; a durable retry can complete it.",
        expected_path="A failed attempt and retry deadline are stored before the worker tries again.",
        control_label="Watch automatic recovery",
        simulated_failure="A deterministic sample adapter delay, not an AI or network timeout.",
    ),
    "rate_limit_retry": ReliabilityScenario(
        id="rate_limit_retry",
        title="Rate limit, then automatic retry",
        summary="The adapter requests a short retry delay once, then succeeds on a later attempt.",
        expected_path="The real worker honors the persisted retry time and preserves earlier checkpoints.",
        control_label="Watch automatic recovery",
        simulated_failure="A fixed local adapter response, not a provider rate limit.",
    ),
    "manual_retry": ReliabilityScenario(
        id="manual_retry",
        title="Failure, then manual retry",
        summary="A step fails permanently once so you can inspect it and choose Retry.",
        expected_path="Earlier checkpoints remain stored; the explicit manual retry starts a new attempt.",
        control_label="Retry after failure",
        simulated_failure="A one-time deterministic adapter failure, not a production service outage.",
    ),
    "pause_resume": ReliabilityScenario(
        id="pause_resume",
        title="Pause, then resume",
        summary="The run enters a persisted waiting state and continues only after you choose Resume.",
        expected_path="The worker resumes the same run without repeating completed checkpoints.",
        control_label="Resume after pause",
        simulated_failure="A local wait-state signal; no candidate or job input is requested.",
    ),
    "cancel_running_step": ReliabilityScenario(
        id="cancel_running_step",
        title="Cancel a running step",
        summary="A short bounded adapter delay leaves time to cancel through the normal run controls.",
        expected_path="The actual cancellation path stops the run and retains completed checkpoints.",
        control_label="Cancel from run controls",
        simulated_failure="A fixed local adapter delay; it does not stop or kill a worker process.",
    ),
}

DATA_NOTICE = (
    "All profiles and job briefs are fictional public examples. The workflow uses a "
    "deterministic adapter; it does not parse these excerpts, call live AI, or submit applications."
)
EXECUTION_NOTICE = (
    "Each experiment is a real owner-scoped PostgreSQL workflow run. If the worker is "
    "offline, the run stays queued; the page never invents progress or timings."
)


def get_sample(sample_id: str) -> ReliabilitySample:
    try:
        return _SAMPLES[sample_id]
    except KeyError:
        raise ValueError("Unsupported reliability sample") from None


def get_scenario(scenario_id: str) -> ReliabilityScenario:
    try:
        return _SCENARIOS[scenario_id]
    except KeyError:
        raise ValueError("Unsupported reliability scenario") from None


def is_reliability_sample(sample_id: object) -> bool:
    return isinstance(sample_id, str) and sample_id in _SAMPLES


def is_reliability_scenario(scenario_id: object) -> bool:
    return isinstance(scenario_id, str) and scenario_id in _SCENARIOS


def get_catalog() -> ReliabilityCatalog:
    return ReliabilityCatalog(
        samples=list(_SAMPLES.values()),
        scenarios=list(_SCENARIOS.values()),
        data_notice=DATA_NOTICE,
        execution_notice=EXECUTION_NOTICE,
    )


def summary_metadata(sample_id: ReliabilitySampleId, scenario_id: ReliabilityScenarioId):
    return get_sample(sample_id), get_scenario(scenario_id)
