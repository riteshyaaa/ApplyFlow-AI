from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response

from backend.app.api.schemas import ErrorResponse
from backend.app.api.workflow_routes import current_owner, execute, mutation_owner, workflow_store
from backend.app.reliability_lab.catalog import get_catalog, get_scenario
from backend.app.reliability_lab.schemas import (
    ReliabilityCatalog,
    ReliabilityRunCreate,
    ReliabilityRunPage,
    ReliabilityRunSummary,
)
from backend.app.workflows.schemas import RetryPolicy, RunInput, SyntheticInput


router = APIRouter(
    prefix="/api/v1/reliability-lab",
    tags=["reliability lab"],
    responses={code: {"model": ErrorResponse} for code in (401, 403, 404, 409, 422, 429, 503)},
)


def bounded_policy(scenario_id: str) -> RetryPolicy:
    if scenario_id == "timeout_retry":
        return RetryPolicy(
            max_attempts=3,
            backoff_base_seconds=0.05,
            max_retry_delay_seconds=0.2,
            step_timeout_seconds=0.25,
        )
    if scenario_id == "cancel_running_step":
        return RetryPolicy(
            max_attempts=3,
            backoff_base_seconds=0.05,
            max_retry_delay_seconds=0.2,
            step_timeout_seconds=8,
        )
    return RetryPolicy(
        max_attempts=3,
        backoff_base_seconds=0.05,
        max_retry_delay_seconds=0.2,
        step_timeout_seconds=3,
    )


@router.get("/catalog", response_model=ReliabilityCatalog, operation_id="getReliabilityCatalog")
def catalog():
    return get_catalog()


@router.get("/runs", response_model=ReliabilityRunPage, operation_id="listReliabilityRuns")
def list_runs(
    limit: int = Query(10, ge=1, le=50),
    offset: int = Query(0, ge=0, le=100_000),
    owner=Depends(current_owner),
    store=Depends(workflow_store),
):
    return store.list_reliability_demos(owner.id, limit, offset)


@router.post(
    "/runs",
    response_model=ReliabilityRunSummary,
    status_code=202,
    operation_id="createReliabilityRun",
)
def create_run(
    payload: ReliabilityRunCreate,
    response: Response,
    owner=Depends(mutation_owner),
    store=Depends(workflow_store),
):
    scenario = get_scenario(payload.scenario_id)
    internal_request = RunInput(
        idempotency_key=payload.idempotency_key,
        input_data=SyntheticInput(sample_id=payload.sample_id),
        configuration=bounded_policy(scenario.id),
    )
    run, created = execute(
        lambda: store.create(
            owner.id,
            internal_request,
            reliability_scenario=scenario.id,
        )
    )
    response.headers["Location"] = f"/api/v1/runs/{run.id}"
    response.headers["Idempotency-Replayed"] = "false" if created else "true"
    return execute(lambda: store.get_reliability_demo(owner.id, run.id))


@router.get("/runs/{run_id}", response_model=ReliabilityRunSummary, operation_id="getReliabilityRun")
def get_run(
    run_id: UUID,
    owner=Depends(current_owner),
    store=Depends(workflow_store),
):
    return execute(lambda: store.get_reliability_demo(owner.id, run_id))
