import hashlib
import re

from backend.app.processing.schemas import Evidence, JobRequirements, Requirement, ResumeProfile, SupportedClaim

SKILLS = ("Python", "JavaScript", "TypeScript", "React", "Next.js", "Node.js", "FastAPI", "Django", "Flask", "SQL", "PostgreSQL", "MySQL", "SQLite", "MongoDB", "Redis", "Docker", "Kubernetes", "AWS", "Azure", "Git", "Linux", "HTML", "CSS", "Java", "C++", "C#", "Go", "Rust", "GraphQL", "REST", "Machine Learning", "TensorFlow", "PyTorch", "Excel", "Communication", "Leadership")
HEADINGS = {"skills", "technical skills", "experience", "work experience", "professional experience", "projects", "education", "certifications", "achievements", "summary", "required", "required skills", "minimum qualifications", "requirements", "qualifications", "preferred", "preferred skills", "preferred qualifications", "nice to have", "responsibilities", "eligibility"}


def normalize(value):
    return re.sub(r"\s+", " ", value.casefold().strip())


def mentioned(term, text):
    return bool(re.search(r"(?<![\w])" + re.escape(term) + r"(?![\w])", text, re.I))


def evidence_from(text, prefix):
    evidence, offset, section = [], 0, "Unspecified"
    for line in text.splitlines(keepends=True):
        stripped = line.strip(" \t\r\n#*:•-")
        if normalize(stripped).rstrip(":") in HEADINGS:
            section = stripped[:100]
        for start in range(0, len(line), 1800):
            chunk = line[start:start + 1800]
            quote = chunk.strip()
            if quote:
                position = offset + start + chunk.index(quote)
                key = hashlib.sha256(f"{position}:{quote}".encode()).hexdigest()[:16]
                evidence.append(Evidence(id=f"{prefix}-{key}", quote=quote, start=position, end=position + len(quote), source_section=section))
        offset += len(line)
        if len(evidence) >= 400:
            break
    return evidence[:400]


def local_profile(text, source_type):
    evidence = evidence_from(text, "resume")
    groups = {name: [] for name in ("skills", "experience", "projects", "education", "certifications", "achievements")}
    seen = set()
    for item in evidence:
        for skill in SKILLS:
            if mentioned(skill, item.quote) and normalize(skill) not in seen:
                groups["skills"].append(SupportedClaim(text=skill, evidence_ids=[item.id]))
                seen.add(normalize(skill))
        section = normalize(item.source_section)
        for field, keywords in {"experience": ["experience"], "projects": ["projects"], "education": ["education"], "certifications": ["certifications"], "achievements": ["achievements"]}.items():
            if any(k in section for k in keywords) and normalize(item.quote).rstrip(":") not in HEADINGS:
                groups[field].append(SupportedClaim(text=item.quote, evidence_ids=[item.id]))
    return ResumeProfile(source_type=source_type, evidence=evidence, extraction_warnings=["Unknown qualifications remain unknown; projects and dates are not converted into professional experience."], **groups)


def local_job(text, metadata):
    evidence = evidence_from(text, "job")
    requirements, seen = [], set()
    for item in evidence:
        line, section = normalize(item.quote), normalize(item.source_section)
        if line.rstrip(":") in HEADINGS:
            continue
        if any(k in line for k in ("work authorization", "sponsorship", "eligible", "citizenship", "right to work")):
            entries = [("eligibility", item.quote, None)]
        elif re.search(r"\b\d+(?:\.\d+)?\+?\s*(?:years|yrs)\b", line):
            years = float(re.search(r"\d+(?:\.\d+)?", line)[0])
            entries = [("experience", item.quote, years)]
        elif any(k in line for k in ("bachelor", "master", "degree", "phd")):
            entries = [("education", item.quote, None)]
        else:
            category = "preferred_skills" if any(k in line + " " + section for k in ("preferred", "nice to have", "bonus", "optional")) else "required_skills" if any(k in line + " " + section for k in ("required", "must", "requirements", "qualifications", "proficien", "experience with")) else "responsibility" if "responsibilit" in section else "ambiguous"
            terms = [skill for skill in SKILLS if mentioned(skill, item.quote)]
            entries = [(category, skill, None) for skill in terms]
            if not entries and category in {"required_skills", "preferred_skills", "responsibility"}:
                entries = [(category, item.quote[:1000], None)]
        for category, term, years in entries:
            key = (category, normalize(term))
            if key in seen:
                continue
            seen.add(key)
            identifier = hashlib.sha256(f"{category}:{normalize(term)}".encode()).hexdigest()[:12]
            requirements.append(Requirement(id=f"requirement-{identifier}", text=term, category=category, evidence_ids=[item.id], minimum_years=years))
    return JobRequirements(title=metadata.title, company=metadata.company, location=metadata.location, requirements=requirements[:150], evidence=evidence, extraction_warnings=["Unlabeled mentions are ambiguous, not automatically required. Unstated qualifications are unknown."])


def validate_evidence(document, evidence):
    expected = {e.id: e for e in evidence_from(document, "resume" if isinstance(evidence[0], Evidence) and evidence[0].id.startswith("resume-") else "job")} if evidence else {}
    for item in evidence:
        if item.id not in expected or expected[item.id].model_dump() != item.model_dump():
            raise ValueError("Evidence does not identify the original source text")


def validate_profile(profile: ResumeProfile, text):
    validate_evidence(text, profile.evidence)
    available = {e.id: e.quote for e in profile.evidence}
    for name in ("skills", "experience", "projects", "education", "certifications", "achievements"):
        for claim in getattr(profile, name):
            if not all(i in available for i in claim.evidence_ids):
                raise ValueError("Unknown candidate evidence")
            source = " ".join(available[i] for i in claim.evidence_ids)
            if normalize(claim.text) not in normalize(source):
                raise ValueError("Candidate claims must quote actual source text")
    return profile


def validate_job(job: JobRequirements, text):
    validate_evidence(text, job.evidence)
    available = {e.id: e.quote for e in job.evidence}
    if len({r.id for r in job.requirements}) != len(job.requirements):
        raise ValueError("Duplicate requirements")
    for requirement in job.requirements:
        if not all(i in available for i in requirement.evidence_ids):
            raise ValueError("Unknown job evidence")
        source = " ".join(available[i] for i in requirement.evidence_ids)
        if normalize(requirement.text) not in normalize(source):
            raise ValueError("Requirement text must occur in its source evidence")
        if requirement.minimum_years is not None and not re.search(rf"\b{requirement.minimum_years:g}\+?\s*(years|yrs)\b", source, re.I):
            raise ValueError("Experience years are not evidenced")
    return job
