import re

from backend.app.processing.evidence import SKILLS, mentioned
from backend.app.processing.schemas import Material, MaterialBundle

REVIEW = "Review every factual claim before sending to an employer. Automated checks do not guarantee factual accuracy."


def local_materials(profile, job, requested, questions):
    skills = profile.skills[:6]
    facts = ", ".join(c.text for c in skills) or "the qualifications quoted in my resume"
    refs = list(dict.fromkeys(i for c in skills for i in c.evidence_ids))
    content = {
        "professional_summary": f"My resume documents {facts}.",
        "cover_letter": f"Dear hiring team,\n\nI am interested in the {job.title or 'advertised'} position. My resume documents {facts}. I would welcome the opportunity to discuss the evidence in my application.\n\n[Your name]",
        "screening_answers": "\n\n".join(f"Question: {q}\nAnswer: [USER INPUT REQUIRED: provide a truthful answer and verify eligibility personally.]" for q in questions) or "[USER INPUT REQUIRED: add screening questions.]",
        "resume_recommendations": "Add specific, truthful evidence for unverified requirements. Do not invent experience, credentials or numerical achievements.",
        "interview_questions": "1. Which project best demonstrates a required skill?\n2. What did you personally contribute?\n3. Which qualifications would you like to clarify with the employer?",
    }
    return MaterialBundle(materials=[Material(material_type=kind, content=content[kind], evidence_ids=refs if kind in {"professional_summary", "cover_letter"} else [], claims=skills if kind in {"professional_summary", "cover_letter"} else [], requires_user_input=kind == "screening_answers", user_review_warnings=[REVIEW, "Deterministic test provider; no live AI was used."], generation_metadata={"provider": "deterministic_test"}) for kind in requested])


def validate_materials(bundle, profile, job, requested, maximum=6000):
    if sorted(m.material_type for m in bundle.materials) != sorted(requested):
        raise ValueError("Generated material selection does not match the request")
    available = {e.id: e.quote for e in profile.evidence + job.evidence}
    resume_source = " ".join(e.quote for e in profile.evidence)
    for material in bundle.materials:
        if len(material.content) > maximum:
            raise ValueError("Generated material exceeds the content limit")
        if any(i not in available for i in material.evidence_ids):
            raise ValueError("Unknown material evidence")
        for claim in material.claims:
            if any(i not in available for i in claim.evidence_ids):
                raise ValueError("Unknown generated claim evidence")
            source = " ".join(available[i] for i in claim.evidence_ids)
            if any(number not in source for number in re.findall(r"\b\d+(?:\.\d+)?%?\b", claim.text)):
                raise ValueError("Unsupported numerical generated claim")
            if any(mentioned(skill, claim.text) and not mentioned(skill, source) for skill in SKILLS):
                raise ValueError("Unsupported skill claim")
        if material.material_type in {"professional_summary", "cover_letter"}:
            # Detection is deliberately conservative; semantic/factual truth is
            # still a user-review task. Referencing a technology is not proof.
            if any(mentioned(skill, material.content) and not mentioned(skill, resume_source) for skill in SKILLS if skill not in {"Communication", "Leadership"}):
                raise ValueError("Generated candidate material mentions an unsupported technology")
            if re.search(r"(authorized to work|do not require sponsorship|citizen of|my salary|my availability)", material.content, re.I):
                raise ValueError("Personal eligibility and preferences must not be inferred")
            if not material.claims:
                material.user_review_warnings.append("Generated factual claims were not individually evidenced; careful review is required.")
        if material.material_type == "screening_answers":
            # Never let a model decide unknown eligibility, salary or availability.
            prefix = "[USER INPUT REQUIRED: verify every answer personally.]\n"
            if not material.content.startswith(prefix):
                material.content = prefix + material.content[:max(0, maximum - 64)]
            material.requires_user_input = True
        if REVIEW not in material.user_review_warnings:
            material.user_review_warnings.append(REVIEW)
        material.user_review_warnings = list(dict.fromkeys(material.user_review_warnings))
    return bundle
