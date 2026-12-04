from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from sqlalchemy.orm import Session

from backend.app.api.schemas import ErrorResponse
from backend.app.core.config import get_settings
from backend.app.database.connection import get_db
from backend.app.services.sessions import find_session, require_csrf
from backend.app.workflows.exceptions import WorkflowConflict, WorkflowRateLimited
from backend.app.workflows.schemas import AnalysisRunInput, EventPage, RunInput, RunPage, RunView, StepView
from backend.app.workflows.states import RUN_TRANSITIONS
from backend.app.workflows.store import WorkflowStore

router = APIRouter(prefix="/api/v1/runs", tags=["development workflows"], responses={
    401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 404: {"model": ErrorResponse},
    409: {"model": ErrorResponse}, 422: {"model": ErrorResponse}, 429: {"model": ErrorResponse}, 503: {"model": ErrorResponse},
})


def workflow_store():
    return WorkflowStore()


def current_owner(request: Request, db: Session = Depends(get_db)):
    row = find_session(db, request.cookies.get(get_settings().cookie_name))
    if row is None:
        raise HTTPException(401, detail={"code": "SESSION_REQUIRED", "message": "Establish a session before accessing workflows."})
    return row


def mutation_owner(owner=Depends(current_owner), x_csrf_token: str | None = Header(default=None)):
    require_csrf(owner, x_csrf_token)
    return owner


def execute(action):
    try:
        return action()
    except LookupError:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "Workflow not found."}) from None
    except WorkflowRateLimited:
        raise HTTPException(429, detail={"code": "RATE_LIMITED", "message": "Too many new workflows. Try again shortly."}, headers={"Retry-After": "60"}) from None
    except ValueError:
        raise HTTPException(422, detail={"code": "INVALID_INPUT", "message": "Check the input fields and supported job URL."}) from None
    except WorkflowConflict as error:
        # Messages originate from fixed application strings, not exception data.
        raise HTTPException(409, detail={"code": "WORKFLOW_CONFLICT", "message": str(error)}) from None


@router.post("", response_model=RunView, status_code=202, operation_id="createRun",
             summary="Queue a synthetic development workflow (not candidate analysis)")
def create_run(payload: RunInput | AnalysisRunInput, response: Response, owner=Depends(mutation_owner), store=Depends(workflow_store)):
    view, created = execute(lambda: store.create(owner.id, payload))
    response.headers["Location"] = f"/api/v1/runs/{view.id}"
    response.headers["Idempotency-Replayed"] = "false" if created else "true"
    return view


@router.get("", response_model=RunPage, operation_id="listRuns")
def list_runs(limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0, le=100_000), status: str | None = None,
              owner=Depends(current_owner), store=Depends(workflow_store)):
    if status is not None and status not in RUN_TRANSITIONS:
        raise HTTPException(422, detail={"code": "INVALID_INPUT", "message": "Unknown workflow status."})
    return store.list(owner.id, limit, offset, status)


@router.get("/{run_id}", response_model=RunView, operation_id="getRun")
def get_run(run_id: UUID, owner=Depends(current_owner), store=Depends(workflow_store)):
    return execute(lambda: store.get(owner.id, run_id))


@router.get("/{run_id}/steps", response_model=list[StepView], operation_id="getRunSteps")
def get_steps(run_id: UUID, owner=Depends(current_owner), store=Depends(workflow_store)):
    return execute(lambda: store.steps(owner.id, run_id))


@router.get("/{run_id}/history", response_model=EventPage, operation_id="getRunHistory")
def get_history(run_id: UUID, cursor: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200),
                owner=Depends(current_owner), store=Depends(workflow_store)):
    return execute(lambda: store.history(owner.id, run_id, cursor, limit))


@router.post("/{run_id}/retry", response_model=RunView, operation_id="retryRun")
def retry_run(run_id: UUID, owner=Depends(mutation_owner), store=Depends(workflow_store)):
    return execute(lambda: store.manual(owner.id, run_id, "retry"))


@router.post("/{run_id}/resume", response_model=RunView, operation_id="resumeRun")
def resume_run(run_id: UUID, owner=Depends(mutation_owner), store=Depends(workflow_store)):
    return execute(lambda: store.manual(owner.id, run_id, "resume"))


@router.post("/{run_id}/cancel", response_model=RunView, operation_id="cancelRun")
def cancel_run(run_id: UUID, owner=Depends(mutation_owner), store=Depends(workflow_store)):
    return execute(lambda: store.cancel(owner.id, run_id))
