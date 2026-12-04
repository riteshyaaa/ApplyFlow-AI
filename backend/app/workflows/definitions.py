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


def get_definition(workflow_type: str, version: int) -> WorkflowDefinition:
    if (workflow_type, version) != (DEVELOPMENT_WORKFLOW.workflow_type, DEVELOPMENT_WORKFLOW.version):
        raise ValueError("Unsupported workflow definition")
    return DEVELOPMENT_WORKFLOW
