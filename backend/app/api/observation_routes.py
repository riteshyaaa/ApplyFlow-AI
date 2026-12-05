import asyncio
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from starlette.background import BackgroundTask

from backend.app.api.workflow_routes import current_owner, execute, workflow_store
from backend.app.api.schemas import ErrorResponse
from backend.app.core.config import get_settings
from backend.app.observability.schemas import AttemptPage, ObservedHistory, SummaryPage, WorkflowSnapshot
from backend.app.observability.streaming import stream_events
from backend.app.workflows.states import RUN_TRANSITIONS

router = APIRouter(prefix="/api/v1/runs", tags=["workflow observability"],
    responses={code: {"model": ErrorResponse} for code in (401, 403, 404, 409, 422, 429, 503)})


@router.get("/summaries", response_model=SummaryPage, operation_id="listRunSummaries")
def summaries(limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0, le=100000), status: str | None = None,
              owner=Depends(current_owner), store=Depends(workflow_store)):
    if status is not None and status not in RUN_TRANSITIONS:
        raise HTTPException(422, detail={"code": "INVALID_INPUT", "message": "Unknown workflow status."})
    return execute(lambda: store.run_summaries(owner.id, limit, offset, status))


@router.get("/{run_id}/snapshot", response_model=WorkflowSnapshot, operation_id="getWorkflowSnapshot")
def snapshot(run_id: UUID, owner=Depends(current_owner), store=Depends(workflow_store)):
    return execute(lambda: store.snapshot(owner.id, run_id))


@router.get("/{run_id}/observations", response_model=ObservedHistory, operation_id="getWorkflowObservations")
def observations(run_id: UUID, cursor: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=200), through: int | None = Query(None, ge=0),
                 owner=Depends(current_owner), store=Depends(workflow_store)):
    return execute(lambda: store.observed_history(owner.id, run_id, cursor, limit, through)[0])


@router.get("/{run_id}/attempts", response_model=AttemptPage, operation_id="listRunAttempts")
def attempts(run_id: UUID, step_key: str | None = Query(None, max_length=80), limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0, le=100000),
             owner=Depends(current_owner), store=Depends(workflow_store)):
    return execute(lambda: store.attempt_page(owner.id, run_id, step_key, limit, offset))


@router.get("/{run_id}/events", response_class=StreamingResponse, operation_id="streamWorkflowEvents",
            responses={200: {"content": {"text/event-stream": {"schema": {"type": "string"}}}}})
async def events(run_id: UUID, request: Request, cursor: str = "0", cursor_run_id: UUID | None = None,
                 last_event_id: str | None = Header(None), store=Depends(workflow_store)):
    # Deliberately no yield-based get_db/current_owner dependency: otherwise a
    # transaction used to authenticate can remain open for the entire stream.
    try:
        owner, position = await asyncio.to_thread(store.prepare_stream, request.cookies.get(get_settings().cookie_name), run_id,
                                                  last_event_id if last_event_id is not None else cursor, cursor_run_id)
    except PermissionError:
        raise HTTPException(401, detail={"code": "SESSION_REQUIRED", "message": "Establish a session before accessing workflows."}) from None
    except Exception as error:
        # Map through the same fixed error classification used by ordinary REST.
        def reject():
            raise error
        return execute(reject)
    limits = request.app.state.stream_limits
    reservation = limits.acquire(owner, store.settings)
    if reservation is None:
        raise HTTPException(429, detail={"code": "STREAM_LIMIT", "message": "Too many active event streams. Close another tab or use polling."}, headers={"Retry-After": "5"})
    return StreamingResponse(stream_events(request, store, owner, run_id, position, limits, reservation),
        media_type="text/event-stream", headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
        background=BackgroundTask(limits.release, reservation))
