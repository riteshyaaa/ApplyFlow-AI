import hashlib
import json
from calendar import monthrange
from datetime import date, datetime, timezone
from decimal import Decimal
from urllib.parse import urlsplit, urlunsplit
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import Float, and_, cast, func, literal_column, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.database.models import AnonymousSession, utcnow
from backend.app.database.processing_models import AnalysisJob, AnalysisResultRecord
from backend.app.database.productivity_models import (
    APPLICATION_STATUSES,
    ApplicationRecord,
    ApplicationStatusHistory,
)
from backend.app.database.workflow_models import WorkflowRun
from backend.app.productivity.schemas import (
    ApplicationCreate,
    ApplicationFromRunCreate,
    ApplicationFollowUpUpdate,
    ApplicationPage,
    ApplicationRevisionInput,
    ApplicationSort,
    ApplicationStatusUpdate,
    ApplicationStatusHistoryView,
    ApplicationUpdate,
    ApplicationView,
    DashboardActivity,
    DashboardSummary,
    FollowUpItem,
    MonthlyCount,
    StatusCount,
)

REAL_PRODUCTIVITY_SOURCES = ("manual", "openai")
ACTIVE_FOLLOW_UP_STATUSES = ("SAVED", "PREPARING", "APPLIED", "INTERVIEWING", "OFFER")


def _not_found() -> HTTPException:
    return HTTPException(
        404, detail={"code": "NOT_FOUND", "message": "Application not found."}
    )


def _conflict(message: str, code: str = "APPLICATION_CONFLICT") -> HTTPException:
    return HTTPException(409, detail={"code": code, "message": message})


def _view(row: ApplicationRecord) -> ApplicationView:
    return ApplicationView(
        id=row.id,
        source_run_id=row.source_run_id,
        source_provider_mode=row.source_provider_mode,
        role_title=row.role_title,
        company=row.company,
        location=row.location,
        employment_type=row.employment_type,
        job_url=row.job_url,
        status=row.status,
        applied_date=row.applied_date,
        follow_up_date=row.follow_up_date,
        follow_up_note=row.follow_up_note,
        notes=row.notes,
        compatibility_score=(
            float(row.compatibility_score)
            if row.compatibility_score is not None
            else None
        ),
        revision=row.revision,
        archived_at=row.archived_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def normalize_job_url(value: str | None) -> str | None:
    """Normalize only URL components that cannot distinguish a job listing."""
    if not value:
        return None
    parsed = urlsplit(value.strip())
    scheme = parsed.scheme.lower()
    host = (parsed.hostname or "").lower()
    if scheme not in {"http", "https"} or not host:
        raise HTTPException(
            422,
            detail={"code": "INVALID_INPUT", "message": "Use a valid HTTP or HTTPS job link."},
        )
    if host.startswith("www."):
        host = host[4:]
    port = parsed.port
    netloc = host
    if port and not ((scheme == "http" and port == 80) or (scheme == "https" and port == 443)):
        netloc = f"{host}:{port}"
    path = parsed.path.rstrip("/") or "/"
    # Keep the query intact: some job boards use query parameters as listing IDs.
    return urlunsplit((scheme, netloc, path, parsed.query, ""))


def _fingerprint(value: dict) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _lock_owner(db: Session, owner_id: UUID) -> None:
    owner = db.scalar(
        select(AnonymousSession).where(AnonymousSession.id == owner_id).with_for_update()
    )
    if owner is None:
        raise _not_found()


def _existing_by_key(db: Session, owner_id: UUID, key: str) -> ApplicationRecord | None:
    return db.scalar(
        select(ApplicationRecord).where(
            ApplicationRecord.owner_id == owner_id,
            ApplicationRecord.idempotency_key == key,
        )
    )


def _raise_duplicate_url() -> None:
    raise _conflict(
        "An active opportunity already uses this job link. Open it or archive it before adding another.",
        "DUPLICATE_APPLICATION",
    )


def _save_new(
    db: Session,
    owner_id: UUID,
    *,
    idempotency_key: str,
    fingerprint: str,
    role_title: str,
    company: str | None,
    location: str | None,
    employment_type: str | None,
    job_url: str | None,
    notes: str,
    follow_up_date: date | None,
    follow_up_note: str,
    source_run_id: UUID | None = None,
    source_provider_mode: str = "manual",
    compatibility_score: float | None = None,
) -> ApplicationView:
    _lock_owner(db, owner_id)
    existing = _existing_by_key(db, owner_id, idempotency_key)
    if existing:
        if existing.idempotency_fingerprint != fingerprint:
            raise _conflict("This request key was already used for different details.")
        return _view(existing)
    if source_run_id:
        existing_run = db.scalar(
            select(ApplicationRecord).where(
                ApplicationRecord.owner_id == owner_id,
                ApplicationRecord.source_run_id == source_run_id,
            )
        )
        if existing_run:
            return _view(existing_run)

    normalized_url = normalize_job_url(job_url)
    if normalized_url:
        duplicate = db.scalar(
            select(ApplicationRecord.id).where(
                ApplicationRecord.owner_id == owner_id,
                ApplicationRecord.normalized_job_url == normalized_url,
                ApplicationRecord.archived_at.is_(None),
            )
        )
        if duplicate:
            _raise_duplicate_url()

    row = ApplicationRecord(
        owner_id=owner_id,
        source_run_id=source_run_id,
        source_provider_mode=source_provider_mode,
        idempotency_key=idempotency_key,
        idempotency_fingerprint=fingerprint,
        role_title=role_title.strip(),
        company=company.strip() if company and company.strip() else None,
        location=location.strip() if location and location.strip() else None,
        employment_type=employment_type.strip() if employment_type and employment_type.strip() else None,
        job_url=job_url,
        normalized_job_url=normalized_url,
        status="SAVED",
        follow_up_date=follow_up_date,
        follow_up_note=follow_up_note,
        notes=notes,
        compatibility_score=compatibility_score,
        revision=1,
    )
    db.add(row)
    db.flush()
    db.add(
        ApplicationStatusHistory(
            application_id=row.id,
            owner_id=owner_id,
            previous_status=None,
            new_status="SAVED",
        )
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        # The owner lock serializes normal creation. This fallback handles a
        # concurrent delete/restore or a connection retry without leaking data.
        existing = _existing_by_key(db, owner_id, idempotency_key)
        if existing and existing.idempotency_fingerprint == fingerprint:
            return _view(existing)
        if source_run_id:
            existing = db.scalar(
                select(ApplicationRecord).where(
                    ApplicationRecord.owner_id == owner_id,
                    ApplicationRecord.source_run_id == source_run_id,
                )
            )
            if existing:
                return _view(existing)
        if normalized_url:
            duplicate = db.scalar(
                select(ApplicationRecord.id).where(
                    ApplicationRecord.owner_id == owner_id,
                    ApplicationRecord.normalized_job_url == normalized_url,
                    ApplicationRecord.archived_at.is_(None),
                )
            )
            if duplicate:
                _raise_duplicate_url()
        raise _conflict("The opportunity changed while it was being saved.")
    db.refresh(row)
    return _view(row)


def create_manual_application(
    db: Session, owner_id: UUID, payload: ApplicationCreate
) -> ApplicationView:
    fields = payload.model_dump(mode="json", exclude={"idempotency_key"})
    return _save_new(
        db,
        owner_id,
        idempotency_key=payload.idempotency_key,
        fingerprint=_fingerprint(fields),
        role_title=payload.role_title,
        company=payload.company,
        location=payload.location,
        employment_type=payload.employment_type,
        job_url=str(payload.job_url) if payload.job_url else None,
        notes=payload.notes,
        follow_up_date=payload.follow_up_date,
        follow_up_note=payload.follow_up_note,
    )


def create_application_from_run(
    db: Session,
    owner_id: UUID,
    run_id: UUID,
    payload: ApplicationFromRunCreate,
) -> ApplicationView:
    run = db.scalar(
        select(WorkflowRun).where(
            WorkflowRun.id == run_id,
            WorkflowRun.owner_id == owner_id,
            WorkflowRun.workflow_type == "resume_analysis",
        )
    )
    if run is None:
        raise _not_found()
    if run.status != "COMPLETED":
        raise HTTPException(
            409,
            detail={
                "code": "ANALYSIS_INCOMPLETE",
                "message": "Only a completed analysis can be saved as an opportunity.",
            },
        )
    result = db.get(AnalysisResultRecord, run_id)
    job = db.scalar(select(AnalysisJob).where(AnalysisJob.run_id == run_id))
    if result is None or job is None:
        raise _not_found()

    parsed_job = result.requirements
    role_title = payload.role_title or parsed_job.get("title")
    if not role_title or not role_title.strip():
        raise HTTPException(
            422,
            detail={
                "code": "ROLE_TITLE_REQUIRED",
                "message": "Add the role title before saving this analysis.",
            },
        )
    fields = payload.model_dump(mode="json", exclude={"idempotency_key"})
    fields["run_id"] = str(run_id)
    score = result.compatibility.get("overall_score")
    return _save_new(
        db,
        owner_id,
        idempotency_key=payload.idempotency_key,
        fingerprint=_fingerprint(fields),
        role_title=role_title,
        company=payload.company if payload.company is not None else parsed_job.get("company"),
        location=payload.location if payload.location is not None else parsed_job.get("location"),
        employment_type=payload.employment_type,
        job_url=(
            str(payload.job_url)
            if payload.job_url
            else job.source_url
        ),
        notes=payload.notes,
        follow_up_date=payload.follow_up_date,
        follow_up_note=payload.follow_up_note,
        source_run_id=run_id,
        source_provider_mode=result.provider_mode,
        compatibility_score=score if isinstance(score, (int, float)) else None,
    )


def _owned_application(
    db: Session, owner_id: UUID, application_id: UUID, *, lock: bool = False
) -> ApplicationRecord:
    query = select(ApplicationRecord).where(
        ApplicationRecord.id == application_id,
        ApplicationRecord.owner_id == owner_id,
    )
    if lock:
        query = query.with_for_update()
    row = db.scalar(query)
    if row is None:
        raise _not_found()
    return row


def get_application(db: Session, owner_id: UUID, application_id: UUID) -> ApplicationView:
    return _view(_owned_application(db, owner_id, application_id))


def list_status_history(
    db: Session, owner_id: UUID, application_id: UUID
) -> list[ApplicationStatusHistoryView]:
    _owned_application(db, owner_id, application_id)
    rows = list(
        db.scalars(
            select(ApplicationStatusHistory)
            .where(
                ApplicationStatusHistory.application_id == application_id,
                ApplicationStatusHistory.owner_id == owner_id,
            )
            .order_by(
                ApplicationStatusHistory.changed_at.asc(),
                ApplicationStatusHistory.id.asc(),
            )
        )
    )
    return [
        ApplicationStatusHistoryView(
            id=row.id,
            previous_status=row.previous_status,
            new_status=row.new_status,
            changed_at=row.changed_at,
        )
        for row in rows
    ]


def _check_revision(row: ApplicationRecord, expected: int) -> None:
    if row.revision != expected:
        raise _conflict(
            "This opportunity changed in another view. Reload it before saving.",
            "STALE_APPLICATION",
        )


def update_application(
    db: Session, owner_id: UUID, application_id: UUID, payload: ApplicationUpdate
) -> ApplicationView:
    row = _owned_application(db, owner_id, application_id, lock=True)
    _check_revision(row, payload.expected_revision)
    fields = payload.model_dump(
        exclude={"expected_revision"},
        exclude_unset=True,
    )
    if "role_title" in fields:
        if fields["role_title"] is None:
            raise HTTPException(
                422,
                detail={"code": "INVALID_INPUT", "message": "Role title cannot be empty."},
            )
        fields["role_title"] = fields["role_title"].strip()
    if "job_url" in fields:
        job_url = str(fields["job_url"]) if fields["job_url"] else None
        normalized = normalize_job_url(job_url)
        if normalized:
            duplicate = db.scalar(
                select(ApplicationRecord.id).where(
                    ApplicationRecord.owner_id == owner_id,
                    ApplicationRecord.id != application_id,
                    ApplicationRecord.normalized_job_url == normalized,
                    ApplicationRecord.archived_at.is_(None),
                )
            )
            if duplicate and row.archived_at is None:
                _raise_duplicate_url()
        fields["job_url"] = job_url
        fields["normalized_job_url"] = normalized
    if "notes" in fields and fields["notes"] is None:
        fields["notes"] = ""
    if "follow_up_note" in fields and fields["follow_up_note"] is None:
        fields["follow_up_note"] = ""
    changed = any(getattr(row, key) != value for key, value in fields.items())
    if changed:
        for key, value in fields.items():
            setattr(row, key, value)
        row.revision += 1
        row.updated_at = utcnow()
        db.commit()
        db.refresh(row)
    return _view(row)


def update_application_status(
    db: Session,
    owner_id: UUID,
    application_id: UUID,
    payload: ApplicationStatusUpdate,
) -> ApplicationView:
    row = _owned_application(db, owner_id, application_id, lock=True)
    _check_revision(row, payload.expected_revision)
    if payload.status == "APPLIED":
        if not payload.confirm_applied:
            raise HTTPException(
                422,
                detail={
                    "code": "APPLICATION_CONFIRMATION_REQUIRED",
                    "message": "Confirm that you submitted this application and provide the date.",
                },
            )
        if payload.applied_date is None:
            raise HTTPException(
                422,
                detail={
                    "code": "APPLICATION_DATE_REQUIRED",
                    "message": "Choose or confirm the application date.",
                },
            )
    previous_status = row.status
    changed = previous_status != payload.status or (
        payload.status == "APPLIED" and row.applied_date != payload.applied_date
    )
    if changed:
        if previous_status != payload.status:
            db.add(
                ApplicationStatusHistory(
                    application_id=row.id,
                    owner_id=owner_id,
                    previous_status=previous_status,
                    new_status=payload.status,
                )
            )
        row.status = payload.status
        if payload.status == "APPLIED":
            row.applied_date = payload.applied_date
        row.revision += 1
        row.updated_at = utcnow()
        db.commit()
        db.refresh(row)
    return _view(row)


def update_follow_up(
    db: Session,
    owner_id: UUID,
    application_id: UUID,
    payload: ApplicationFollowUpUpdate,
) -> ApplicationView:
    row = _owned_application(db, owner_id, application_id, lock=True)
    _check_revision(row, payload.expected_revision)
    if row.follow_up_date != payload.follow_up_date or row.follow_up_note != payload.follow_up_note:
        row.follow_up_date = payload.follow_up_date
        row.follow_up_note = payload.follow_up_note
        row.revision += 1
        row.updated_at = utcnow()
        db.commit()
        db.refresh(row)
    return _view(row)


def archive_application(
    db: Session,
    owner_id: UUID,
    application_id: UUID,
    payload: ApplicationRevisionInput,
    *,
    restore: bool,
) -> ApplicationView:
    row = _owned_application(db, owner_id, application_id, lock=True)
    _check_revision(row, payload.expected_revision)
    target = None if restore else utcnow()
    if restore and row.normalized_job_url:
        duplicate = db.scalar(
            select(ApplicationRecord.id).where(
                ApplicationRecord.owner_id == owner_id,
                ApplicationRecord.id != application_id,
                ApplicationRecord.normalized_job_url == row.normalized_job_url,
                ApplicationRecord.archived_at.is_(None),
            )
        )
        if duplicate:
            _raise_duplicate_url()
    if row.archived_at is None and restore:
        return _view(row)
    if row.archived_at is not None and not restore:
        return _view(row)
    row.archived_at = target
    row.revision += 1
    row.updated_at = utcnow()
    db.commit()
    db.refresh(row)
    return _view(row)


def delete_application(db: Session, owner_id: UUID, application_id: UUID) -> None:
    row = _owned_application(db, owner_id, application_id, lock=True)
    db.delete(row)
    db.commit()


def _escape_search(value: str) -> str:
    return value.replace("/", "//").replace("%", "/%").replace("_", "/_")


def _application_filters(
    *,
    owner_id: UUID,
    search: str | None,
    status: str | None,
    archived: bool,
    employment_type: str | None,
    date_from: date | None,
    date_to: date | None,
    follow_up: str,
    local_today: date,
    score_min: float | None,
    score_max: float | None,
):
    filters = [ApplicationRecord.owner_id == owner_id]
    filters.append(
        ApplicationRecord.archived_at.is_not(None)
        if archived
        else ApplicationRecord.archived_at.is_(None)
    )
    if status:
        filters.append(ApplicationRecord.status == status)
    if employment_type:
        filters.append(ApplicationRecord.employment_type == employment_type)
    if date_from:
        filters.append(ApplicationRecord.applied_date >= date_from)
    if date_to:
        filters.append(ApplicationRecord.applied_date <= date_to)
    if follow_up == "overdue":
        filters.append(
            and_(
                ApplicationRecord.follow_up_date.is_not(None),
                ApplicationRecord.follow_up_date < local_today,
            )
        )
    elif follow_up == "today":
        filters.append(ApplicationRecord.follow_up_date == local_today)
    elif follow_up == "upcoming":
        filters.append(ApplicationRecord.follow_up_date > local_today)
    elif follow_up == "none":
        filters.append(ApplicationRecord.follow_up_date.is_(None))
    if score_min is not None:
        filters.append(ApplicationRecord.compatibility_score >= score_min)
    if score_max is not None:
        filters.append(ApplicationRecord.compatibility_score <= score_max)
    if search and search.strip():
        escaped = _escape_search(search.strip())
        pattern = f"%{escaped}%"
        filters.append(
            or_(
                ApplicationRecord.role_title.ilike(pattern, escape="/"),
                ApplicationRecord.company.ilike(pattern, escape="/"),
                ApplicationRecord.location.ilike(pattern, escape="/"),
                ApplicationRecord.notes.ilike(pattern, escape="/"),
            )
        )
    return filters


def list_applications(
    db: Session,
    owner_id: UUID,
    *,
    search: str | None = None,
    status: str | None = None,
    archived: bool = False,
    employment_type: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    follow_up: str = "all",
    local_today: date | None = None,
    score_min: float | None = None,
    score_max: float | None = None,
    sort: ApplicationSort = "created_desc",
    limit: int = 25,
    offset: int = 0,
) -> ApplicationPage:
    if date_from and date_to and date_from > date_to:
        raise HTTPException(
            422,
            detail={"code": "INVALID_INPUT", "message": "Start date must come before end date."},
        )
    if score_min is not None and score_max is not None and score_min > score_max:
        raise HTTPException(
            422,
            detail={"code": "INVALID_INPUT", "message": "Minimum score must not exceed maximum score."},
        )
    today = local_today or datetime.now(timezone.utc).date()
    filters = _application_filters(
        owner_id=owner_id,
        search=search,
        status=status,
        archived=archived,
        employment_type=employment_type,
        date_from=date_from,
        date_to=date_to,
        follow_up=follow_up,
        local_today=today,
        score_min=score_min,
        score_max=score_max,
    )
    order = {
        "created_desc": (ApplicationRecord.created_at.desc(), ApplicationRecord.id.asc()),
        "created_asc": (ApplicationRecord.created_at.asc(), ApplicationRecord.id.asc()),
        "updated_desc": (ApplicationRecord.updated_at.desc(), ApplicationRecord.id.asc()),
        "score_desc": (
            ApplicationRecord.compatibility_score.desc().nullslast(),
            ApplicationRecord.created_at.desc(),
            ApplicationRecord.id.asc(),
        ),
        "follow_up_asc": (
            ApplicationRecord.follow_up_date.asc().nullslast(),
            ApplicationRecord.created_at.desc(),
            ApplicationRecord.id.asc(),
        ),
        "applied_desc": (
            ApplicationRecord.applied_date.desc().nullslast(),
            ApplicationRecord.created_at.desc(),
            ApplicationRecord.id.asc(),
        ),
    }[sort]
    total = db.scalar(
        select(func.count()).select_from(ApplicationRecord).where(*filters)
    ) or 0
    rows = list(
        db.scalars(
            select(ApplicationRecord)
            .where(*filters)
            .order_by(*order)
            .limit(limit)
            .offset(offset)
        )
    )
    return ApplicationPage(
        items=[_view(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
        has_more=offset + len(rows) < total,
    )


def _month_add(value: date, delta: int) -> date:
    month_index = value.year * 12 + value.month - 1 + delta
    year, month0 = divmod(month_index, 12)
    month = month0 + 1
    return date(year, month, min(value.day, monthrange(year, month)[1]))


def _activity_title(role_title: str, company: str | None) -> str:
    return f"{role_title} at {company}" if company else role_title


def dashboard_summary(
    db: Session, owner_id: UUID, local_today: date | None = None
) -> DashboardSummary:
    today = local_today or datetime.now(timezone.utc).date()
    eligible_apps = [
        ApplicationRecord.owner_id == owner_id,
        ApplicationRecord.archived_at.is_(None),
        ApplicationRecord.source_provider_mode.in_(REAL_PRODUCTIVITY_SOURCES),
    ]
    run_provider = WorkflowRun.input_data["provider"].as_string() == "openai"
    real_runs = [
        WorkflowRun.owner_id == owner_id,
        WorkflowRun.workflow_type == "resume_analysis",
        run_provider,
    ]
    run_counts = {
        status: int(
            db.scalar(
                select(func.count())
                .select_from(WorkflowRun)
                .where(*real_runs, WorkflowRun.status == status)
            )
            or 0
        )
        for status in ("COMPLETED", "FAILED")
    }
    opportunity_count = sum(run_counts.values())
    saved_count = int(
        db.scalar(
            select(func.count())
            .select_from(ApplicationRecord)
            .where(*eligible_apps)
        )
        or 0
    )
    submitted_count = int(
        db.scalar(
            select(func.count())
            .select_from(ApplicationRecord)
            .where(*eligible_apps, ApplicationRecord.status == "APPLIED")
        )
        or 0
    )
    interview_count = int(
        db.scalar(
            select(func.count())
            .select_from(ApplicationRecord)
            .where(*eligible_apps, ApplicationRecord.status == "INTERVIEWING")
        )
        or 0
    )
    upcoming_filters = (
        *eligible_apps,
        ApplicationRecord.follow_up_date >= today,
        ApplicationRecord.status.in_(ACTIVE_FOLLOW_UP_STATUSES),
    )
    upcoming_count = int(
        db.scalar(
            select(func.count())
            .select_from(ApplicationRecord)
            .where(*upcoming_filters)
        )
        or 0
    )
    follow_up_rows = list(
        db.scalars(
            select(ApplicationRecord)
            .where(*upcoming_filters)
            .order_by(ApplicationRecord.follow_up_date.asc(), ApplicationRecord.id.asc())
            .limit(8)
        )
    )
    status_counts_raw = db.execute(
        select(ApplicationRecord.status, func.count())
        .where(*eligible_apps)
        .group_by(ApplicationRecord.status)
    ).all()
    status_counts = {status: int(count) for status, count in status_counts_raw}

    score_value = db.scalar(
        select(
            func.avg(
                cast(
                    AnalysisResultRecord.compatibility["overall_score"].as_string(),
                    Float,
                )
            )
        )
        .join(WorkflowRun, WorkflowRun.id == AnalysisResultRecord.run_id)
        .where(
            WorkflowRun.owner_id == owner_id,
            WorkflowRun.workflow_type == "resume_analysis",
            WorkflowRun.status == "COMPLETED",
            AnalysisResultRecord.provider_mode == "openai",
            AnalysisResultRecord.compatibility["overall_score"].as_string().is_not(None),
        )
    )
    average_score = float(score_value) if score_value is not None else None

    current_month = date(today.year, today.month, 1)
    first_month = _month_add(current_month, -5)
    month_bucket = func.date_trunc(
        literal_column("'month'"), ApplicationRecord.created_at
    )
    month_counts = db.execute(
        select(month_bucket, func.count())
        .where(
            *eligible_apps,
            ApplicationRecord.created_at >= datetime(
                first_month.year, first_month.month, 1, tzinfo=timezone.utc
            ),
        )
        .group_by(month_bucket)
    ).all()
    month_map: dict[str, int] = {}
    for month_value, count in month_counts:
        if isinstance(month_value, datetime):
            label = month_value.astimezone(timezone.utc).strftime("%Y-%m")
        else:
            label = str(month_value)[:7]
        month_map[label] = int(count)
    monthly = [
        MonthlyCount(
            month=_month_add(current_month, delta).strftime("%Y-%m"),
            count=month_map.get(_month_add(current_month, delta).strftime("%Y-%m"), 0),
        )
        for delta in range(-5, 1)
    ]

    status_history = list(
        db.execute(
            select(ApplicationStatusHistory, ApplicationRecord)
            .join(
                ApplicationRecord,
                ApplicationRecord.id == ApplicationStatusHistory.application_id,
            )
            .where(
                ApplicationStatusHistory.owner_id == owner_id,
                ApplicationRecord.owner_id == owner_id,
                ApplicationRecord.source_provider_mode.in_(REAL_PRODUCTIVITY_SOURCES),
            )
            .order_by(
                ApplicationStatusHistory.changed_at.desc(),
                ApplicationStatusHistory.id.desc(),
            )
            .limit(12)
        )
    )
    created_rows = list(
        db.scalars(
            select(ApplicationRecord)
            .where(
                ApplicationRecord.owner_id == owner_id,
                ApplicationRecord.source_provider_mode.in_(REAL_PRODUCTIVITY_SOURCES),
            )
            .order_by(ApplicationRecord.created_at.desc(), ApplicationRecord.id.desc())
            .limit(12)
        )
    )
    recent_runs = list(
        db.scalars(
            select(WorkflowRun)
            .where(
                *real_runs,
                WorkflowRun.status.in_(("COMPLETED", "FAILED")),
            )
            .order_by(WorkflowRun.updated_at.desc(), WorkflowRun.id.desc())
            .limit(12)
        )
    )
    activities: list[DashboardActivity] = []
    for row in created_rows:
        activities.append(
            DashboardActivity(
                id=f"application-created-{row.id}",
                activity_type="application_created",
                title=f"Saved {_activity_title(row.role_title, row.company)}",
                detail="Opportunity added to your tracker.",
                created_at=row.created_at,
                application_id=row.id,
                run_id=row.source_run_id,
            )
        )
    for history, row in status_history:
        activities.append(
            DashboardActivity(
                id=f"status-{history.id}",
                activity_type="status_changed",
                title=f"{_activity_title(row.role_title, row.company)} · {history.new_status.title()}",
                detail=(
                    f"Status changed from {history.previous_status.title()}."
                    if history.previous_status
                    else "Initial tracker status."
                ),
                created_at=history.changed_at,
                application_id=row.id,
                run_id=row.source_run_id,
            )
        )
    for run in recent_runs:
        completed = run.status == "COMPLETED"
        activities.append(
            DashboardActivity(
                id=f"analysis-{run.id}",
                activity_type="analysis_completed" if completed else "analysis_failed",
                title="Resume analysis completed" if completed else "Resume analysis failed",
                detail=(
                    "Open the stored evidence and results."
                    if completed
                    else (run.error_message or "Review the saved run details.")
                ),
                created_at=run.updated_at,
                run_id=run.id,
            )
        )
    activities.sort(key=lambda item: (item.created_at, item.id), reverse=True)

    return DashboardSummary(
        local_today=today,
        opportunities_analyzed=opportunity_count,
        completed_analyses=run_counts["COMPLETED"],
        failed_analyses=run_counts["FAILED"],
        saved_opportunities=saved_count,
        submitted_applications=submitted_count,
        active_interviews=interview_count,
        upcoming_follow_ups=upcoming_count,
        average_compatibility_score=average_score,
        status_breakdown=[
            StatusCount(status=status, count=status_counts.get(status, 0))
            for status in APPLICATION_STATUSES
        ],
        monthly_opportunities=monthly,
        activity=activities[:15],
        follow_ups=[
            FollowUpItem(
                application_id=row.id,
                role_title=row.role_title,
                company=row.company,
                status=row.status,
                follow_up_date=row.follow_up_date,
                follow_up_note=row.follow_up_note,
            )
            for row in follow_up_rows
            if row.follow_up_date is not None
        ],
    )
