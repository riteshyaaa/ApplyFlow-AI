from dataclasses import dataclass


@dataclass(frozen=True)
class WorkflowDefinition:
    workflow_type: str
    version: int
    steps: tuple[str, ...]


DEVELOPMENT_WORKFLOW = WorkflowDefinition("deterministic_development", 1, (
    "validate_input", "parse_resume", "retrieve_job", "extract_requirements",
    "analyze_compatibility", "generate_materials", "validate_results", "persist_results",
))
ANALYSIS_WORKFLOW = WorkflowDefinition("resume_analysis", 1, DEVELOPMENT_WORKFLOW.steps)


def get_definition(workflow_type: str, version: int) -> WorkflowDefinition:
    for definition in (DEVELOPMENT_WORKFLOW, ANALYSIS_WORKFLOW):
        if (workflow_type, version) == (definition.workflow_type, definition.version):
            return definition
    raise ValueError("Unsupported workflow definition")
