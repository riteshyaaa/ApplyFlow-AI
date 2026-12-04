import io
import uuid

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
from sqlalchemy.orm import Session

from backend.app.database.connection import get_engine
from backend.app.database.processing_models import ResumeRecord
from backend.app.workflows.schemas import AnalysisRunInput

RESUME = """Skills
Python, React, PostgreSQL, Git
Professional experience
3 years of professional software development using Python.
Projects
Built a React application with PostgreSQL and FastAPI.
Education
Bachelor of Computer Science
"""
JOB = """Required skills
Python
React
Preferred skills
Docker
Experience
At least 2 years of professional software development.
Education
Bachelor of Computer Science
Responsibilities
Build accessible, reliable applications.
"""


def pdf_bytes(text=RESUME, *, encrypted=False, pages=1):
    writer = PdfWriter()
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"), NameObject("/BaseFont"): NameObject("/Helvetica")})
    font_ref = writer._add_object(font)
    for _ in range(pages):
        page = writer.add_blank_page(width=612, height=792)
        page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})})
        stream = DecodedStreamObject()
        instructions = ["BT /F1 10 Tf 50 740 Td"]
        for line in text.splitlines():
            escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            instructions.append(f"({escaped}) Tj 0 -14 Td")
        instructions.append("ET")
        stream.set_data("\n".join(instructions).encode("latin-1", errors="replace"))
        page[NameObject("/Contents")] = writer._add_object(stream)
    if encrypted:
        writer.encrypt("test-only-pdf-password")
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


def analysis(workflow, *, provider="deterministic_test", text=RESUME, job=JOB, injection=None, materials=None, questions=None):
    store, owner = workflow
    with Session(get_engine()) as db:
        resume = ResumeRecord(owner_id=owner, source_type="pasted", extracted_text=text, extraction_warnings=[])
        db.add(resume)
        db.commit()
        resume_id = resume.id
    request = AnalysisRunInput(workflow_type="resume_analysis", idempotency_key="analysis-" + uuid.uuid4().hex,
        input_data={"resume_id": resume_id, "provider": provider, "ai_consent": provider == "openai",
                    "job": {"description": job} if job else {"url": "https://jobs.lever.co/example/fixture"},
                    "materials": materials if materials is not None else ["professional_summary", "cover_letter"]},
        configuration={"backoff_base_seconds": 0.01, "max_retry_delay_seconds": 0.05, "step_timeout_seconds": 5})
    request.input_data.screening_questions = questions or []
    return store.create(owner, request, injection=injection)[0], resume_id
