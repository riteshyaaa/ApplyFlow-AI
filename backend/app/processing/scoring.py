"""Deterministic evidence coverage. No model ever chooses the overall score."""
import re

from backend.app.processing.evidence import mentioned, normalize
from backend.app.processing.schemas import CategoryScore, CompatibilityResult, JobRequirements, Match, ResumeProfile

WEIGHTS = {"required_skills": 0.5, "preferred_skills": 0.2, "experience": 0.2, "education": 0.1}
LIMITATIONS = [
    "Resume-evidence compatibility heuristic, not an ATS score, hiring probability or guarantee of suitability.",
    "Missing evidence is unverified, not proof that a qualification is absent.",
    "Projects and education do not establish professional employment; eligibility requires separate user confirmation.",
]


def match_requirement(requirement, profile):
    classification, refs, reason = "unverified", [], "The supplied resume does not explicitly verify this requirement."
    if requirement.category == "eligibility":
        return Match(requirement_id=requirement.id, classification="unverified", candidate_evidence_ids=[], explanation="Eligibility and work authorization require truthful user confirmation.", review_required=True)
    claims = profile.skills if "skills" in requirement.category else profile.education if requirement.category == "education" else profile.experience
    if requirement.category == "experience":
        required = requirement.minimum_years
        for claim in claims:
            # Only explicit professional/employment years; never derive from dates.
            match = re.search(r"(\d+(?:\.\d+)?)\+?\s*(?:years|yrs)(?:\s+of)?\s+(?:professional|employment|industry|commercial)", claim.text, re.I)
            if required is not None and match and claim.certainty == "explicit":
                classification = "supported" if float(match[1]) >= required else "not_satisfied"
                refs = claim.evidence_ids
                reason = "Compared explicitly stated professional experience years; no project/date inference."
                break
    else:
        for claim in claims:
            if claim.certainty != "explicit":
                continue
            if mentioned(requirement.text, claim.text) or (requirement.category == "education" and any(mentioned(word, claim.text) for word in ("bachelor", "master", "phd") if mentioned(word, requirement.text))):
                classification, refs, reason = "supported", claim.evidence_ids, "Explicit candidate evidence supports this requirement."
                break
        if classification == "unverified" and normalize(requirement.text) == "sql":
            compatible = [c for c in claims if normalize(c.text) in {"postgresql", "mysql", "sqlite"} and c.certainty == "explicit"]
            if compatible:
                classification, refs, reason = "partially_supported", compatible[0].evidence_ids, "A relational database is evidenced; broad SQL proficiency remains for review."
    return Match(requirement_id=requirement.id, classification=classification, candidate_evidence_ids=refs, explanation=reason)


def score(profile: ResumeProfile, job: JobRequirements):
    distinct = {}
    for requirement in job.requirements:
        distinct.setdefault((requirement.category, normalize(requirement.text)), requirement)
    requirements = list(distinct.values())
    matches = [(r, match_requirement(r, profile)) for r in requirements]
    applicable = {category: weight for category, weight in WEIGHTS.items() if any(r.category == category for r in requirements)}
    denominator = sum(applicable.values())
    weights = {category: weight / denominator for category, weight in applicable.items()} if denominator else {}
    categories = []
    for category, weight in weights.items():
        values = [1 if m.classification == "supported" else 0.5 if m.classification == "partially_supported" else 0 for r, m in matches if r.category == category]
        coverage = 100 * sum(values) / len(values)
        categories.append(CategoryScore(category=category, score=round(coverage, 6), effective_weight=weight, contribution=round(coverage * weight, 6)))
    active = [m for r, m in matches if r.category in WEIGHTS]
    eligibility = [m for r, m in matches if r.category == "eligibility"]
    missing = [m for m in active if m.classification in {"unverified", "not_satisfied"}]
    return CompatibilityResult(
        state="scored" if categories else "insufficient_information",
        overall_score=round(sum(c.contribution for c in categories), 2) if categories else None,
        category_scores=categories, effective_weights=weights,
        matched_requirements=[m for m in active if m.classification == "supported"],
        partially_matched_requirements=[m for m in active if m.classification == "partially_supported"],
        unverified_requirements=missing, eligibility_flags=eligibility,
        evidence_references=profile.evidence + job.evidence,
        recommendations=["Add truthful, specific evidence for unverified requirements; do not add skills you do not have."] if missing else ["Review source evidence and all generated claims before use."],
        limitations=LIMITATIONS,
    )
