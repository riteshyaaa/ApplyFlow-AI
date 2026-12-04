from backend.app.workflows.adapters import DeterministicDevelopmentAdapter


def adapter_for(workflow_type, store):
    if workflow_type == "deterministic_development":
        return DeterministicDevelopmentAdapter()
    if workflow_type == "resume_analysis":
        from backend.app.processing.adapter import ResumeAnalysisAdapter
        return ResumeAnalysisAdapter(store)
    raise ValueError("Unsupported processing adapter")
