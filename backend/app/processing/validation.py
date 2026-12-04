from backend.app.processing.evidence import validate_job, validate_profile
from backend.app.processing.materials import validate_materials
from backend.app.processing.schemas import AnalysisCheckpoint, CompatibilityResult, JobRequirements, MaterialBundle, ResumeProfile
from backend.app.processing.scoring import score


def validate_checkpoint(context, result):
    result = AnalysisCheckpoint.model_validate(result)
    if result.step_key != context.step_key:
        raise ValueError("Mismatched checkpoint")
    data = result.data
    key = context.step_key
    if key == "parse_resume":
        profile = ResumeProfile.model_validate(data["profile"])
        validate_profile(profile, context.source_data["resume_text"])
    elif key == "retrieve_job":
        if not 40 <= len(data["description"]) <= 40000:
            raise ValueError("Invalid persisted job text")
    elif key == "extract_requirements":
        validate_job(JobRequirements.model_validate(data["job"]), context.dependencies["retrieve_job"]["data"]["description"])
    elif key == "analyze_compatibility":
        actual = CompatibilityResult.model_validate(data["compatibility"])
        expected = score(ResumeProfile.model_validate(context.dependencies["parse_resume"]["data"]["profile"]), JobRequirements.model_validate(context.dependencies["extract_requirements"]["data"]["job"]))
        if actual.model_dump() != expected.model_dump():
            raise ValueError("Non-reproducible score")
    elif key == "generate_materials":
        profile = ResumeProfile.model_validate(context.dependencies["parse_resume"]["data"]["profile"])
        job = JobRequirements.model_validate(context.dependencies["extract_requirements"]["data"]["job"])
        validated = validate_materials(MaterialBundle.model_validate(data["bundle"]), profile, job, context.input_data.materials)
        result.data["bundle"] = validated.model_dump()
    elif key in {"validate_input", "validate_results", "persist_results"}:
        if data.get("validated") is not True or data.get("schema_version") != 1:
            raise ValueError("Invalid validation checkpoint")
    return result


def validate_saved_checkpoint(workflow_type, step_key, data):
    if workflow_type == "deterministic_development":
        from backend.app.workflows.schemas import StepResult
        return StepResult.model_validate(data)
    result = AnalysisCheckpoint.model_validate(data)
    if result.step_key != step_key:
        raise ValueError("Checkpoint identity mismatch")
    schemas = {"parse_resume": ("profile", ResumeProfile), "extract_requirements": ("job", JobRequirements), "analyze_compatibility": ("compatibility", CompatibilityResult), "generate_materials": ("bundle", MaterialBundle)}
    if step_key in schemas:
        field, schema = schemas[step_key]
        schema.model_validate(result.data[field])
    return result
