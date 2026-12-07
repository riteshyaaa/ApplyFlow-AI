from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.app.api.schemas import DeletionResult, ErrorResponse
from backend.app.api.workflow_routes import current_owner, mutation_owner
from backend.app.database.connection import get_db
from backend.app.productivity.applications import (
    archive_application,
    create_application_from_run,
    create_manual_application,
    dashboard_summary,
    delete_application,
    get_application,
    list_applications,
    list_status_history,
    update_application,
    update_application_status,
    update_follow_up,
)
from backend.app.productivity.exports import (
    export_analysis,
    export_applications_csv,
)
from backend.app.productivity.materials import (
    list_material_versions,
    reset_material_version,
    save_material_version,
)
from backend.app.productivity.schemas import (
    ApplicationCreate,
    ApplicationFollowUpUpdate,
    ApplicationFromRunCreate,
    ApplicationPage,
    ApplicationRevisionInput,
    ApplicationSort,
    ApplicationStatus,
    ApplicationStatusUpdate,
    ApplicationStatusHistoryView,
    ApplicationUpdate,
    ApplicationView,
    AnalysisExportInput,
    DashboardSummary,
    ExportFile,
    ExportSection,
    FollowUpFilter,
    MaterialEditInput,
    MaterialResetInput,
    MaterialVersionPage,
    MaterialVersionView,
)

router = APIRouter(
    prefix="/api/v1",
    tags=["productivity"],
    responses={
        code: {"model": ErrorResponse}
        for code in (401, 403, 404, 409, 413, 422, 503)
    },
)


@router.get("/dashboard", response_model=DashboardSummary, operation_id="getProductivityDashboard")
def get_dashboard(
    local_today: date | None = Query(None),
    owner=Depends(current_owner),
    db: Session = Depends(get_db),
):
    return dashboard_summary(db, owner.id, local_today)


@router.get(
    "/applications/export",
    response_model=ExportFile,
    operation_id="exportApplicationsCsv",
)
def export_applications(
    search: str | None = Query(None, max_length=160),
    status: ApplicationStatus | None = Query(None),
    archived: bool = Query(False),
    employment_type: str | None = Query(None, max_length=24),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    follow_up: FollowUpFilter = Query("all"),
    local_today: date | None = Query(None),
    score_min: float | None = Query(None, ge=0, le=100),
    score_max: float | None = Query(None, ge=0, le=100),
    sort: ApplicationSort = Query("created_desc"),
    include_notes: bool = Query(False),
    owner=Depends(current_owner),
    db: Session = Depends(get_db),
):
    return export_applications_csv(
        db,
        owner.id,
        search=search,
        status=status,
        archived=archived,
        employment_type=employment_type,
        date_from=date_from,
        date_to=date_to,
        follow_up=follow_up,
        local_today=local_today,
        score_min=score_min,
        score_max=score_max,
        sort=sort,
        include_notes=include_notes,
    )


@router.get(
    "/applications",
    response_model=ApplicationPage,
    operation_id="listApplications",
)
def get_applications(
    search: str | None = Query(None, max_length=160),
    status: ApplicationStatus | None = Query(None),
    archived: bool = Query(False),
    employment_type: str | None = Query(None, max_length=24),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    follow_up: FollowUpFilter = Query("all"),
    local_today: date | None = Query(None),
    score_min: float | None = Query(None, ge=0, le=100),
    score_max: float | None = Query(None, ge=0, le=100),
    sort: ApplicationSort = Query("created_desc"),
    limit: int = Query(25, ge=1, le=100),
    offset: int = Query(0, ge=0, le=100_000),
    owner=Depends(current_owner),
    db: Session = Depends(get_db),
):
    return list_applications(
        db,
        owner.id,
        search=search,
        status=status,
        archived=archived,
        employment_type=employment_type,
        date_from=date_from,
        date_to=date_to,
        follow_up=follow_up,
        local_today=local_today,
        score_min=score_min,
        score_max=score_max,
        sort=sort,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/applications",
    response_model=ApplicationView,
    status_code=201,
    operation_id="createApplication",
)
def post_application(
    payload: ApplicationCreate,
    owner=Depends(mutation_owner),
    db: Session = Depends(get_db),
):
    return create_manual_application(db, owner.id, payload)


@router.post(
    "/runs/{run_id}/save-application",
    response_model=ApplicationView,
    status_code=201,
    operation_id="saveAnalysisAsApplication",
)
def post_save_analysis(
    run_id: UUID,
    payload: ApplicationFromRunCreate,
    owner=Depends(mutation_owner),
    db: Session = Depends(get_db),
):
    return create_application_from_run(db, owner.id, run_id, payload)


@router.get(
    "/applications/{application_id}",
    response_model=ApplicationView,
    operation_id="getApplication",
)
def get_one_application(
    application_id: UUID,
    owner=Depends(current_owner),
    db: Session = Depends(get_db),
):
    return get_application(db, owner.id, application_id)


@router.get(
    "/applications/{application_id}/status-history",
    response_model=list[ApplicationStatusHistoryView],
    operation_id="getApplicationStatusHistory",
)
def get_application_history(
    application_id: UUID,
    owner=Depends(current_owner),
    db: Session = Depends(get_db),
):
    return list_status_history(db, owner.id, application_id)


@router.patch(
    "/applications/{application_id}",
    response_model=ApplicationView,
    operation_id="updateApplication",
)
def patch_application(
    application_id: UUID,
    payload: ApplicationUpdate,
    owner=Depends(mutation_owner),
    db: Session = Depends(get_db),
):
    return update_application(db, owner.id, application_id, payload)


@router.patch(
    "/applications/{application_id}/status",
    response_model=ApplicationView,
    operation_id="updateApplicationStatus",
)
def patch_application_status(
    application_id: UUID,
    payload: ApplicationStatusUpdate,
    owner=Depends(mutation_owner),
    db: Session = Depends(get_db),
):
    return update_application_status(db, owner.id, application_id, payload)


@router.patch(
    "/applications/{application_id}/follow-up",
    response_model=ApplicationView,
    operation_id="updateApplicationFollowUp",
)
def patch_application_follow_up(
    application_id: UUID,
    payload: ApplicationFollowUpUpdate,
    owner=Depends(mutation_owner),
    db: Session = Depends(get_db),
):
    return update_follow_up(db, owner.id, application_id, payload)


@router.post(
    "/applications/{application_id}/archive",
    response_model=ApplicationView,
    operation_id="archiveApplication",
)
def post_archive_application(
    application_id: UUID,
    payload: ApplicationRevisionInput,
    owner=Depends(mutation_owner),
    db: Session = Depends(get_db),
):
    return archive_application(
        db, owner.id, application_id, payload, restore=False
    )


@router.post(
    "/applications/{application_id}/restore",
    response_model=ApplicationView,
    operation_id="restoreApplication",
)
def post_restore_application(
    application_id: UUID,
    payload: ApplicationRevisionInput,
    owner=Depends(mutation_owner),
    db: Session = Depends(get_db),
):
    return archive_application(db, owner.id, application_id, payload, restore=True)


@router.delete(
    "/applications/{application_id}",
    response_model=DeletionResult,
    operation_id="deleteApplication",
)
def delete_one_application(
    application_id: UUID,
    owner=Depends(mutation_owner),
    db: Session = Depends(get_db),
):
    delete_application(db, owner.id, application_id)
    return DeletionResult(deleted=True)


@router.get(
    "/runs/{run_id}/materials",
    response_model=MaterialVersionPage,
    operation_id="listRunMaterials",
)
def get_materials(
    run_id: UUID,
    owner=Depends(current_owner),
    db: Session = Depends(get_db),
):
    return list_material_versions(db, owner.id, run_id)


@router.patch(
    "/runs/{run_id}/materials/{material_id}",
    response_model=MaterialVersionView,
    operation_id="updateRunMaterial",
)
def patch_material(
    run_id: UUID,
    material_id: UUID,
    payload: MaterialEditInput,
    owner=Depends(mutation_owner),
    db: Session = Depends(get_db),
):
    return save_material_version(
        db,
        owner.id,
        run_id,
        material_id,
        payload.expected_revision,
        payload.content,
    )


@router.post(
    "/runs/{run_id}/materials/{material_id}/reset",
    response_model=MaterialVersionView,
    operation_id="resetRunMaterial",
)
def post_reset_material(
    run_id: UUID,
    material_id: UUID,
    payload: MaterialResetInput,
    owner=Depends(mutation_owner),
    db: Session = Depends(get_db),
):
    return reset_material_version(
        db,
        owner.id,
        run_id,
        material_id,
        payload.expected_revision,
    )


@router.post(
    "/runs/{run_id}/export",
    response_model=ExportFile,
    operation_id="createAnalysisExport",
)
def post_analysis_export(
    run_id: UUID,
    payload: AnalysisExportInput,
    owner=Depends(current_owner),
    db: Session = Depends(get_db),
):
    return export_analysis(db, owner.id, run_id, payload.format, payload.sections)
