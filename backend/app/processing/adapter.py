from backend.app.processing.evidence import validate_job, validate_profile
from backend.app.processing.jobs import retrieve_job
from backend.app.processing.materials import validate_materials
from backend.app.processing.providers import DeterministicTestProvider, OpenAIProvider
from backend.app.processing.schemas import AnalysisCheckpoint, JobRequirements, MaterialBundle, ResumeProfile
from backend.app.processing.scoring import score
from backend.app.workflows.exceptions import StepFailure


class ResumeAnalysisAdapter:
    def __init__(self, store, provider_factory=None, job_fetcher=None):
        self.store, self.provider_factory = store, provider_factory
        self.job_fetcher = job_fetcher or retrieve_job

    async def execute(self, context):
        key, dependencies = context.step_key, context.dependencies
        inputs, source = context.input_data, context.source_data
        injection = context.injection
        if injection and injection.step_key == key and inputs.provider == "deterministic_test":
            if injection.scenario == "delay":
                import asyncio
                await asyncio.sleep(injection.delay_seconds)
            if injection.scenario in {"timeout_once", "rate_limit_once"} and context.attempt_number == 1:
                raise StepFailure("AI_TEMPORARY_FAILURE" if injection.scenario == "timeout_once" else "AI_RATE_LIMITED", retryable=True, retry_after=0.02)
        provider = None
        if key in {"parse_resume", "extract_requirements", "generate_materials"}:
            provider = self.provider_factory(context) if self.provider_factory else DeterministicTestProvider() if inputs.provider == "deterministic_test" else OpenAIProvider(self.store.settings, self.store, context)
        try:
            if key == "validate_input":
                data = {"validated": True, "schema_version": 1}
            elif key == "parse_resume":
                profile = await provider.extract_resume_profile(source["resume_text"], source["source_type"])
                validate_profile(profile, source["resume_text"])
                data = {"profile": profile.model_dump()}
            elif key == "retrieve_job":
                description = source["job_description"].strip()
                if not description:
                    description = await self.job_fetcher(inputs.job.url, self.store.settings)
                data = {"description": description, "source": "pasted" if source["job_description"].strip() else "supported_url"}
            elif key == "extract_requirements":
                text = dependencies["retrieve_job"]["data"]["description"]
                job = await provider.extract_job_requirements(text, inputs.job)
                validate_job(job, text)
                data = {"job": job.model_dump()}
            elif key == "analyze_compatibility":
                profile = ResumeProfile.model_validate(dependencies["parse_resume"]["data"]["profile"])
                job = JobRequirements.model_validate(dependencies["extract_requirements"]["data"]["job"])
                data = {"compatibility": score(profile, job).model_dump()}
            elif key == "generate_materials":
                profile = ResumeProfile.model_validate(dependencies["parse_resume"]["data"]["profile"])
                job = JobRequirements.model_validate(dependencies["extract_requirements"]["data"]["job"])
                bundle = await provider.generate_application_materials(profile, job, inputs.materials, inputs.screening_questions) if inputs.materials else MaterialBundle(materials=[])
                validate_materials(bundle, profile, job, inputs.materials, self.store.settings.max_material_characters)
                for material in bundle.materials:
                    material.generation_metadata.update({"provider": "user_input_required" if material.material_type == "screening_answers" else inputs.provider, "workflow_attempt": context.attempt_number})
                data = {"bundle": bundle.model_dump()}
            else:
                # Revalidate the complete result before final atomic persistence.
                profile = ResumeProfile.model_validate(dependencies["parse_resume"]["data"]["profile"])
                job = JobRequirements.model_validate(dependencies["extract_requirements"]["data"]["job"])
                validate_materials(MaterialBundle.model_validate(dependencies["generate_materials"]["data"]["bundle"]), profile, job, inputs.materials)
                data = {"validated": True, "schema_version": 1}
            return AnalysisCheckpoint(step_key=key, data=data)
        except (ValueError, KeyError, TypeError):
            raise StepFailure("AI_INVALID_OUTPUT", retryable=context.cycle_attempt < 2) from None
