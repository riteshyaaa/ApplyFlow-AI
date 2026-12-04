import pytest

from backend.app.processing.evidence import local_job, local_profile, validate_job, validate_profile
from backend.app.processing.schemas import JobInput
from backend.app.processing.scoring import score
from backend.tests.processing_helpers import JOB, RESUME


def compute(resume=RESUME, job=JOB):
    return score(local_profile(resume, "pasted"), local_job(job, JobInput(description=job)))


def test_known_categories_weights_and_score_are_reproducible():
    result = compute()
    assert result.overall_score == 80
    assert {c.category: c.score for c in result.category_scores} == {"required_skills": 100, "preferred_skills": 0, "experience": 100, "education": 100}
    assert sum(result.effective_weights.values()) == pytest.approx(1)
    assert result.model_dump() == compute().model_dump()


def test_only_required_skills_normalizes_to_full_weight():
    result = compute(job="Required skills\nPython\nReact\nResponsibilities\nBuild accessible reliable applications for customers.")
    assert result.overall_score == 100
    assert result.effective_weights == {"required_skills": 1.0}


def test_partial_database_sql_match_and_unverified_not_false_deficiency():
    result = compute(job="Required skills\nSQL\nNext.js\nMachine Learning\nResponsibilities\nBuild software.")
    assert result.overall_score == pytest.approx(16.67)
    assert len(result.partially_matched_requirements) == 1
    assert all(m.classification == "unverified" for m in result.unverified_requirements)


def test_projects_do_not_imply_professional_years():
    result = compute(resume="Skills\nPython\nProjects\n5 years building academic projects using Python in coursework.")
    experience = next(c for c in result.category_scores if c.category == "experience")
    assert experience.score == 0


def test_explicit_insufficient_experience_is_separate_from_missing():
    result = compute(resume=RESUME.replace("3 years", "1 years"))
    assert any(m.classification == "not_satisfied" for m in result.unverified_requirements)


def test_duplicate_skills_do_not_change_scores():
    job = "Required skills\nPython\nReact\nResponsibilities\nDevelop reliable applications."
    assert compute(job=job).overall_score == compute(job=job.replace("Python", "Python\npython\nPython")).overall_score


def test_insufficient_information_has_no_invented_number():
    result = compute(job="We are an inclusive team looking for an enthusiastic intern. Join us to learn.")
    assert result.state == "insufficient_information" and result.overall_score is None


def test_invalid_evidence_and_invented_experience_are_rejected():
    profile = local_profile(RESUME, "pasted")
    profile.skills[0].evidence_ids = ["missing-id"]
    with pytest.raises(ValueError):
        validate_profile(profile, RESUME)
    job = local_job(JOB, JobInput(description=JOB))
    job.requirements[0].text = "Unsupported secret technology"
    with pytest.raises(ValueError):
        validate_job(job, JOB)


def test_eligibility_not_scored_or_falsely_answered():
    job = JOB + "\nEligibility\nWork authorization and sponsorship status required."
    result = compute(job=job)
    assert result.overall_score == 80
    assert result.eligibility_flags[0].classification == "unverified"
