from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


MaterialType = Literal["professional_summary", "cover_letter", "screening_answers", "resume_recommendations", "interview_questions"]


class Evidence(StrictModel):
    id: str = Field(max_length=80)
    quote: str = Field(min_length=1, max_length=2000)
    start: int = Field(ge=0)
    end: int = Field(ge=1)
    source_section: str = Field(default="Unspecified", max_length=100)


class SupportedClaim(StrictModel):
    text: str = Field(min_length=1, max_length=2000)
    evidence_ids: list[str] = Field(min_length=1, max_length=30)
    certainty: Literal["explicit", "inferred", "unverified"] = "explicit"


class ResumeProfile(StrictModel):
    schema_version: Literal[1] = 1
    source_type: Literal["pdf", "txt", "pasted"]
    professional_summary: str = Field(default="", max_length=3000)
    skills: list[SupportedClaim] = Field(default_factory=list, max_length=100)
    experience: list[SupportedClaim] = Field(default_factory=list, max_length=60)
    projects: list[SupportedClaim] = Field(default_factory=list, max_length=60)
    education: list[SupportedClaim] = Field(default_factory=list, max_length=30)
    certifications: list[SupportedClaim] = Field(default_factory=list, max_length=30)
    achievements: list[SupportedClaim] = Field(default_factory=list, max_length=60)
    evidence: list[Evidence] = Field(max_length=400)
    extraction_warnings: list[str] = Field(default_factory=list, max_length=30)


class Requirement(StrictModel):
    id: str = Field(max_length=80)
    text: str = Field(min_length=1, max_length=1000)
    category: Literal["required_skills", "preferred_skills", "experience", "education", "responsibility", "eligibility", "ambiguous"]
    evidence_ids: list[str] = Field(min_length=1, max_length=20)
    minimum_years: float | None = Field(default=None, ge=0, le=60)


class JobRequirements(StrictModel):
    schema_version: Literal[1] = 1
    title: str | None = Field(default=None, max_length=160)
    company: str | None = Field(default=None, max_length=160)
    location: str | None = Field(default=None, max_length=160)
    work_arrangement: str | None = Field(default=None, max_length=100)
    requirements: list[Requirement] = Field(max_length=150)
    evidence: list[Evidence] = Field(max_length=400)
    extraction_warnings: list[str] = Field(default_factory=list, max_length=30)


class JobInput(StrictModel):
    description: str = Field(default="", max_length=40000)
    url: str | None = Field(default=None, max_length=2000)
    title: str | None = Field(default=None, max_length=160)
    company: str | None = Field(default=None, max_length=160)
    location: str | None = Field(default=None, max_length=160)

    @model_validator(mode="after")
    def needs_source(self):
        if len(self.description.strip()) < 40 and not self.url:
            raise ValueError("Paste a job description of at least 40 characters or provide a supported public URL")
        return self


class AnalysisInput(StrictModel):
    resume_id: UUID
    job: JobInput
    provider: Literal["openai", "deterministic_test"] = "openai"
    ai_consent: bool = False
    materials: list[MaterialType] = Field(default_factory=lambda: ["professional_summary", "cover_letter"], max_length=5)
    screening_questions: list[str] = Field(default_factory=list, max_length=10)

    @model_validator(mode="after")
    def bounded_questions(self):
        if any(not q.strip() or len(q) > 1000 for q in self.screening_questions):
            raise ValueError("Screening questions must contain 1–1000 characters")
        if len(set(self.materials)) != len(self.materials):
            raise ValueError("Choose each material only once")
        if self.provider == "openai" and not self.ai_consent:
            raise ValueError("Explicit consent is required before sending data to the AI provider")
        return self


class ResumeTextInput(StrictModel):
    text: str = Field(min_length=40, max_length=50000)


class ResumeView(StrictModel):
    id: UUID
    source_type: str
    extracted_text: str
    character_count: int
    extraction_warnings: list[str]
    created_at: datetime


class Match(StrictModel):
    requirement_id: str
    classification: Literal["supported", "partially_supported", "unverified", "not_satisfied"]
    candidate_evidence_ids: list[str]
    explanation: str
    review_required: bool = True


class CategoryScore(StrictModel):
    category: str
    score: float = Field(ge=0, le=100)
    effective_weight: float = Field(ge=0, le=1)
    contribution: float = Field(ge=0, le=100)


class CompatibilityResult(StrictModel):
    schema_version: Literal[1] = 1
    scoring_policy_version: Literal["evidence-coverage-v1"] = "evidence-coverage-v1"
    state: Literal["scored", "insufficient_information"]
    overall_score: float | None = Field(ge=0, le=100)
    category_scores: list[CategoryScore]
    effective_weights: dict[str, float]
    matched_requirements: list[Match]
    partially_matched_requirements: list[Match]
    unverified_requirements: list[Match]
    eligibility_flags: list[Match]
    evidence_references: list[Evidence]
    recommendations: list[str]
    limitations: list[str]
    formula: str = "sum(category_coverage * normalized_applicable_weight); supported=1, partial=0.5, unverified=0"


class Material(StrictModel):
    material_type: MaterialType
    content: str = Field(min_length=1, max_length=6000)
    evidence_ids: list[str] = Field(default_factory=list, max_length=100)
    claims: list[SupportedClaim] = Field(default_factory=list, max_length=40)
    user_review_warnings: list[str] = Field(default_factory=list, max_length=30)
    requires_user_input: bool = False
    generation_metadata: dict = Field(default_factory=dict)


class MaterialBundle(StrictModel):
    schema_version: Literal[1] = 1
    materials: list[Material] = Field(max_length=5)


class AnalysisCheckpoint(StrictModel):
    schema_version: Literal[1] = 1
    adapter: Literal["resume-analysis-v1"] = "resume-analysis-v1"
    step_key: str
    data: dict


class ProvideInput(StrictModel):
    idempotency_key: str = Field(min_length=8, max_length=128, pattern=r"^[A-Za-z0-9_.:-]+$")
    description: str = Field(min_length=40, max_length=40000)


class Capabilities(StrictModel):
    phase: int = 3
    live_ai_available: bool
    providers: list[str]
    file_types: list[str] = ["pdf", "txt"]
    max_upload_bytes: int
    max_resume_characters: int
    max_job_characters: int
    max_screening_questions: int = 10
    supported_job_hosts: list[str]
    privacy_notice: str


class AnalysisResults(StrictModel):
    run_id: UUID
    provider_mode: str
    profile: ResumeProfile
    job: JobRequirements
    compatibility: CompatibilityResult
    materials: list[Material]
    provider_usage: list[dict]
    review_notice: str = "Review all generated claims before sending. This heuristic is not an ATS score, hiring probability or factual-accuracy guarantee."
