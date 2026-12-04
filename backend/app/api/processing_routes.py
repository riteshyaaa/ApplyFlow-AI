from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.api.workflow_routes import current_owner, execute, mutation_owner, workflow_store
from backend.app.api.schemas import ErrorResponse
from backend.app.core.config import get_settings
from backend.app.database.connection import get_db
from backend.app.database.models import AnonymousSession
from backend.app.database.processing_models import AnalysisJob, ResumeRecord
from backend.app.database.workflow_models import WorkflowRun
from backend.app.processing.documents import DocumentError, clean_text, extract_document
from backend.app.processing.jobs import SUPPORTED_HOSTS
from backend.app.processing.providers import live_available
from backend.app.processing.schemas import AnalysisResults, Capabilities, ProvideInput, ResumeTextInput, ResumeView
from backend.app.workflows.schemas import RunView

router = APIRouter(prefix="/api/v1", tags=["resume analysis"], responses={status: {"model": ErrorResponse} for status in (401, 403, 404, 409, 413, 422, 429, 503)})


def resume_view(row):
    return ResumeView(id=row.id, source_type=row.source_type, extracted_text=row.extracted_text, character_count=len(row.extracted_text), extraction_warnings=row.extraction_warnings, created_at=row.created_at)


def save_resume(db, owner, source, text, warnings):
    db.scalar(select(AnonymousSession).where(AnonymousSession.id == owner.id).with_for_update())
    count = db.scalar(select(func.count()).select_from(ResumeRecord).where(ResumeRecord.owner_id == owner.id))
    if count >= 20:
        raise HTTPException(429, detail={"code": "RESUME_LIMIT", "message": "Delete an old resume before uploading another."})
    row = ResumeRecord(owner_id=owner.id, source_type=source, extracted_text=text, extraction_warnings=warnings)
    db.add(row)
    db.commit()
    db.refresh(row)
    return resume_view(row)


@router.get("/capabilities", response_model=Capabilities, operation_id="getCapabilities")
def capabilities():
    settings = get_settings()
    return Capabilities(live_ai_available=live_available(settings), providers=(["openai"] if live_available(settings) else []) + ["deterministic_test"],
        max_upload_bytes=settings.max_upload_bytes, max_resume_characters=settings.max_resume_characters,
        max_job_characters=settings.max_job_characters, supported_job_hosts=list(SUPPORTED_HOSTS),
        max_screening_questions=settings.max_screening_questions,
        privacy_notice="Extracted resume text and results are stored for your anonymous session. Original uploads are not retained. Live AI sends necessary resume/job evidence to OpenAI through Replit AI Integrations; provider retention depends on that service. Contact redaction is best effort. Delete the resume or entire session to remove local stored data. Lost cookies cannot be recovered.")


@router.post("/resumes", response_model=ResumeView, status_code=201, operation_id="createResumeText")
def create_text(payload: ResumeTextInput, owner=Depends(mutation_owner), db: Session = Depends(get_db)):
    try:
        text, warnings = clean_text(payload.text, get_settings().max_resume_characters)
        return save_resume(db, owner, "pasted", text, warnings)
    except DocumentError as error:
        raise HTTPException(error.status, detail={"code": error.code, "message": error.message}) from None


@router.post("/resumes/upload", response_model=ResumeView, status_code=201, operation_id="uploadResume")
def upload_resume(file: UploadFile = File(...), owner=Depends(mutation_owner), db: Session = Depends(get_db)):
    try:
        content = file.file.read(get_settings().max_upload_bytes + 1)
        source, text, warnings = extract_document(content, file.filename or "", get_settings())
        return save_resume(db, owner, source, text, warnings)
    except DocumentError as error:
        raise HTTPException(error.status, detail={"code": error.code, "message": error.message}) from None
    finally:
        file.file.close()


@router.get("/resumes/{resume_id}", response_model=ResumeView, operation_id="getResume")
def get_resume(resume_id: UUID, owner=Depends(current_owner), db: Session = Depends(get_db)):
    row = db.scalar(select(ResumeRecord).where(ResumeRecord.id == resume_id, ResumeRecord.owner_id == owner.id))
    if row is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "Resume not found."})
    return resume_view(row)


@router.delete("/resumes/{resume_id}", response_model=dict[str, bool], operation_id="deleteResume")
def delete_resume(resume_id: UUID, owner=Depends(mutation_owner), db: Session = Depends(get_db)):
    db.scalar(select(AnonymousSession).where(AnonymousSession.id == owner.id).with_for_update())
    row = db.scalar(select(ResumeRecord).where(ResumeRecord.id == resume_id, ResumeRecord.owner_id == owner.id))
    if row is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "Resume not found."})
    # Erase the full dependent run, including private checkpoints and histories.
    # Row locks serialize with worker writes; missing runs fence late execution.
    runs = list(db.scalars(select(WorkflowRun).join(AnalysisJob, AnalysisJob.run_id == WorkflowRun.id).where(AnalysisJob.resume_id == row.id, WorkflowRun.owner_id == owner.id).with_for_update(of=WorkflowRun)))
    for run in runs:
        db.delete(run)
    db.flush()
    db.delete(row)
    db.commit()
    return {"deleted": True}


@router.get("/runs/{run_id}/results", response_model=AnalysisResults, operation_id="getAnalysisResults")
def get_results(run_id: UUID, owner=Depends(current_owner), store=Depends(workflow_store)):
    return execute(lambda: store.results(owner.id, run_id))


@router.post("/runs/{run_id}/provide-input", response_model=RunView, operation_id="provideRunInput")
def provide_input(run_id: UUID, payload: ProvideInput, owner=Depends(mutation_owner), store=Depends(workflow_store)):
    return execute(lambda: store.provide_input(owner.id, run_id, payload))
