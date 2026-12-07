from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.api.schemas import DeletionResult, ErrorResponse, Foundation, HealthStatus, ReadinessStatus, SessionPreferences, SessionView
from backend.app.core.config import Settings, get_settings
from backend.app.database.connection import get_db
from backend.app.database.models import AnonymousSession
from backend.app.database.workflow_models import WorkflowRun, WorkflowStep, StepAttempt, WorkflowEvent
from backend.app.database.processing_models import ResumeRecord, AnalysisJob, AnalysisResultRecord, GeneratedMaterial, ProviderCall
from backend.app.database.productivity_models import ApplicationRecord, ApplicationStatusHistory, GeneratedMaterialVersion
from backend.app.services.foundation import get_foundation
from backend.app.services.sessions import create_session, find_session, require_csrf

router = APIRouter(prefix="/api")
errors = {401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 422: {"model": ErrorResponse}, 503: {"model": ErrorResponse}}


@router.get("/healthz", response_model=HealthStatus, operation_id="healthCheck", tags=["health"])
@router.get("/v1/health", response_model=HealthStatus, operation_id="getHealth", tags=["health"])
def health():
    return HealthStatus(status="ok")


@router.get("/v1/ready", response_model=ReadinessStatus, operation_id="getReadiness", tags=["health"], responses={503: {"model": ErrorResponse}})
def readiness(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        # Checks all required columns, not merely whether a TCP connection works.
        db.execute(select(AnonymousSession).limit(0))
        for model in (
            WorkflowRun, WorkflowStep, StepAttempt, WorkflowEvent,
            ResumeRecord, AnalysisJob, AnalysisResultRecord, GeneratedMaterial, ProviderCall,
            ApplicationRecord, ApplicationStatusHistory, GeneratedMaterialVersion,
        ):
            db.execute(select(model).limit(0))
    except SQLAlchemyError:
        raise HTTPException(503, detail={"code": "NOT_READY", "message": "The service is not ready. Please try again shortly."}) from None
    return ReadinessStatus(status="ready", database="connected", schema_state="current")


@router.get("/v1/foundation", response_model=Foundation, operation_id="getFoundation", tags=["foundation"])
def foundation():
    return get_foundation()


@router.get("/v1/session", response_model=SessionView, operation_id="getSession", tags=["session"], responses=errors)
def current_session(request: Request, response: Response, db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    row = find_session(db, request.cookies.get(settings.cookie_name))
    if row is None:
        # The proxy may share an address across visitors: this is a conservative
        # single-instance guard, not a production IP abuse-prevention system.
        address = request.client.host if request.client else "unknown"
        if not request.app.state.session_limiter.allow(address, settings.session_creation_limit):
            raise HTTPException(429, detail={"code": "RATE_LIMITED", "message": "Too many new sessions. Try again later."}, headers={"Retry-After": "3600"})
        row, token = create_session(db, settings)
        response.set_cookie(settings.cookie_name, token, httponly=True, secure=settings.cookie_secure, samesite="lax", path="/", max_age=settings.session_days * 86400)
    return SessionView.model_validate(row)


@router.patch("/v1/session", response_model=SessionView, operation_id="updateSession", tags=["session"], responses=errors)
def update_session(
    preferences: SessionPreferences,
    request: Request,
    x_csrf_token: str | None = Header(default=None),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    row = find_session(db, request.cookies.get(settings.cookie_name))
    require_csrf(row, x_csrf_token)
    for key, value in preferences.model_dump(exclude_unset=True).items():
        setattr(row, key, value)
    db.commit()
    db.refresh(row)
    return SessionView.model_validate(row)


@router.delete("/v1/session", response_model=DeletionResult, operation_id="deleteSession", tags=["session"], responses=errors)
def delete_session(
    request: Request, response: Response,
    x_csrf_token: str | None = Header(default=None),
    db: Session = Depends(get_db), settings: Settings = Depends(get_settings),
):
    row = find_session(db, request.cookies.get(settings.cookie_name))
    require_csrf(row, x_csrf_token)
    db.delete(row)
    db.commit()
    response.delete_cookie(settings.cookie_name, path="/", secure=settings.cookie_secure, httponly=True, samesite="lax")
    return DeletionResult(deleted=True)
