import csv
import json
from datetime import date, datetime, timezone
from io import StringIO
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.database.processing_models import (
    AnalysisResultRecord,
    GeneratedMaterial,
)
from backend.app.database.productivity_models import GeneratedMaterialVersion
from backend.app.database.workflow_models import WorkflowRun, WorkflowStep
from backend.app.productivity.applications import list_applications
from backend.app.productivity.schemas import (
    ApplicationSort,
    ExportFile,
    ExportSection,
    FollowUpFilter,
)

DEFAULT_ANALYSIS_SECTIONS: tuple[ExportSection, ...] = (
    "overview",
    "requirements",
    "compatibility",
    "evidence",
    "recommendations",
    "limitations",
    "materials",
    "workflow",
)
CSV_EXPORT_LIMIT = 5000


def _safe_run(db: Session, owner_id: UUID, run_id: UUID):
    run = db.scalar(
        select(WorkflowRun).where(
            WorkflowRun.id == run_id,
            WorkflowRun.owner_id == owner_id,
            WorkflowRun.workflow_type == "resume_analysis",
        )
    )
    if run is None:
        raise HTTPException(
            404, detail={"code": "NOT_FOUND", "message": "Analysis not found."}
        )
    if run.status != "COMPLETED":
        raise HTTPException(
            409,
            detail={
                "code": "ANALYSIS_INCOMPLETE",
                "message": "Export is available after the analysis completes.",
            },
        )
    result = db.get(AnalysisResultRecord, run_id)
    if result is None:
        raise HTTPException(
            404, detail={"code": "NOT_FOUND", "message": "Analysis results not found."}
        )
    return run, result


def _md_escape(value: object) -> str:
    text_value = str(value)
    for character in ("\\", "`", "*", "_", "[", "]", "<", ">", "#", "|"):
        text_value = text_value.replace(character, f"\\{character}")
    return text_value


def _analysis_export_payload(
    db: Session,
    owner_id: UUID,
    run_id: UUID,
    sections: list[ExportSection],
) -> dict:
    run, result = _safe_run(db, owner_id, run_id)
    selected = set(sections)
    requirements = result.requirements
    compatibility = result.compatibility
    payload: dict = {"schema_version": 1, "selected_sections": sections}

    if "overview" in selected:
        payload["overview"] = {
            "run_id": str(run.id),
            "status": run.status,
            "provider_mode": result.provider_mode,
            "job_title": requirements.get("title"),
            "company": requirements.get("company"),
            "location": requirements.get("location"),
            "overall_score": compatibility.get("overall_score"),
            "created_at": run.created_at.isoformat() if run.created_at else None,
            "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        }
    if "requirements" in selected:
        payload["requirements"] = {
            "title": requirements.get("title"),
            "company": requirements.get("company"),
            "location": requirements.get("location"),
            "requirements": requirements.get("requirements", []),
            "extraction_warnings": requirements.get("extraction_warnings", []),
        }
    if "compatibility" in selected:
        payload["compatibility"] = compatibility
    if "evidence" in selected:
        payload["evidence"] = {
            "resume": result.profile.get("evidence", []),
            "job": requirements.get("evidence", []),
            "references": compatibility.get("evidence_references", []),
        }
    if "recommendations" in selected:
        payload["recommendations"] = compatibility.get("recommendations", [])
    if "limitations" in selected:
        payload["limitations"] = {
            "score": compatibility.get("limitations", []),
            "resume_extraction": result.profile.get("extraction_warnings", []),
            "job_extraction": requirements.get("extraction_warnings", []),
            "review_notice": (
                "This heuristic is not an ATS score, hiring probability or factual-accuracy guarantee."
            ),
        }
    if "materials" in selected:
        materials = list(
            db.scalars(
                select(GeneratedMaterial)
                .where(GeneratedMaterial.run_id == run_id)
                .order_by(GeneratedMaterial.material_type.asc())
            )
        )
        material_ids = [material.id for material in materials]
        versions: dict[UUID, GeneratedMaterialVersion] = {}
        if material_ids:
            rows = list(
                db.scalars(
                    select(GeneratedMaterialVersion)
                    .where(
                        GeneratedMaterialVersion.owner_id == owner_id,
                        GeneratedMaterialVersion.generated_material_id.in_(material_ids),
                    )
                    .order_by(
                        GeneratedMaterialVersion.generated_material_id.asc(),
                        GeneratedMaterialVersion.revision.desc(),
                    )
                )
            )
            for row in rows:
                versions.setdefault(row.generated_material_id, row)
        payload["materials"] = [
            {
                "material_type": material.material_type,
                "content": (
                    versions[material.id].content
                    if material.id in versions
                    else material.content
                ),
                "based_on_user_edit": material.id in versions
                and not versions[material.id].is_reset,
                "evidence_ids": material.evidence_ids,
                "claims": material.claims,
                "review_warnings": material.warnings,
                "requires_user_input": material.requires_user_input,
            }
            for material in materials
        ]
    if "workflow" in selected:
        steps = list(
            db.scalars(
                select(WorkflowStep)
                .where(WorkflowStep.run_id == run_id)
                .order_by(WorkflowStep.step_order.asc())
            )
        )
        payload["workflow"] = {
            "run_id": str(run.id),
            "status": run.status,
            "provider_mode": result.provider_mode,
            "created_at": run.created_at.isoformat() if run.created_at else None,
            "started_at": run.started_at.isoformat() if run.started_at else None,
            "completed_at": run.completed_at.isoformat() if run.completed_at else None,
            "steps": [
                {
                    "key": step.step_key,
                    "status": step.status,
                    "attempt_count": step.attempt_count,
                    "duration_ms": step.duration_ms,
                }
                for step in steps
            ],
        }
    return payload


def _to_markdown(payload: dict) -> str:
    output: list[str] = ["# ApplyFlow AI analysis export", ""]
    overview = payload.get("overview", {})
    if overview:
        output.extend(
            [
                "## Overview",
                f"- Run: `{overview.get('run_id', '')}`",
                f"- Status: {_md_escape(overview.get('status', ''))}",
                f"- Provider: {_md_escape(overview.get('provider_mode', ''))}",
            ]
        )
        for field, label in (
            ("job_title", "Role"),
            ("company", "Company"),
            ("location", "Location"),
            ("overall_score", "Evidence coverage"),
        ):
            value = overview.get(field)
            if value is not None:
                output.append(f"- {label}: {_md_escape(value)}")
        output.append("")
    if "requirements" in payload:
        requirements = payload["requirements"]
        output.extend(["## Job requirements", ""])
        if requirements.get("title"):
            output.append(f"**Role:** {_md_escape(requirements['title'])}")
        if requirements.get("company"):
            output.append(f"**Company:** {_md_escape(requirements['company'])}")
        for requirement in requirements.get("requirements", []):
            output.append(
                f"- {_md_escape(requirement.get('text', ''))} "
                f"({_md_escape(requirement.get('category', ''))})"
            )
        output.append("")
    if "compatibility" in payload:
        compatibility = payload["compatibility"]
        score = compatibility.get("overall_score")
        output.extend(
            [
                "## Compatibility",
                f"- Result: {_md_escape(score if score is not None else 'Unavailable')}",
                f"- Scoring policy: {_md_escape(compatibility.get('scoring_policy_version', ''))}",
                "- This is evidence coverage, not an ATS score or hiring probability.",
                "",
            ]
        )
        for category in compatibility.get("category_scores", []):
            output.append(
                f"- {_md_escape(category.get('category', ''))}: "
                f"{_md_escape(category.get('score', 'Unavailable'))}"
            )
        output.append("")
    if "evidence" in payload:
        output.extend(["## Evidence", ""])
        evidence = payload["evidence"]
        for section, label in (("resume", "Resume evidence"), ("job", "Job evidence")):
            entries = evidence.get(section, [])
            if entries:
                output.append(f"### {label}")
                for item in entries:
                    output.append(
                        f"- “{_md_escape(item.get('quote', ''))}” "
                        f"({_md_escape(item.get('source_section', ''))})"
                    )
                output.append("")
    if "recommendations" in payload:
        output.extend(["## Recommendations", ""])
        output.extend(f"- {_md_escape(item)}" for item in payload["recommendations"])
        output.append("")
    if "limitations" in payload:
        output.extend(["## Limitations and review notes", ""])
        limitations = payload["limitations"]
        for label, items in (
            ("Score", limitations.get("score", [])),
            ("Resume extraction", limitations.get("resume_extraction", [])),
            ("Job extraction", limitations.get("job_extraction", [])),
        ):
            for item in items:
                output.append(f"- {label}: {_md_escape(item)}")
        output.append(f"- {_md_escape(limitations.get('review_notice', ''))}")
        output.append("")
    if "materials" in payload:
        output.extend(["## Generated materials", ""])
        for material in payload["materials"]:
            output.append(f"### {_md_escape(material['material_type'])}")
            for line in str(material["content"]).splitlines():
                output.append(f"> {_md_escape(line)}")
            output.append("")
    if "workflow" in payload:
        output.extend(["## Workflow details", ""])
        for step in payload["workflow"].get("steps", []):
            output.append(
                f"- {_md_escape(step['key'])}: {_md_escape(step['status'])}; "
                f"{step['attempt_count']} attempt(s); "
                f"{_md_escape(step['duration_ms'] if step['duration_ms'] is not None else 'unavailable')} ms"
            )
        output.append("")
    return "\n".join(output).rstrip() + "\n"


def export_analysis(
    db: Session,
    owner_id: UUID,
    run_id: UUID,
    output_format: str,
    sections: list[ExportSection] | None,
) -> ExportFile:
    selected = list(dict.fromkeys(sections or DEFAULT_ANALYSIS_SECTIONS))
    payload = _analysis_export_payload(db, owner_id, run_id, selected)
    if output_format == "json":
        content = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True)
        return ExportFile(
            filename=f"applyflow-analysis-{run_id}.json",
            content_type="application/json",
            content=content,
        )
    return ExportFile(
        filename=f"applyflow-analysis-{run_id}.md",
        content_type="text/markdown",
        content=_to_markdown(payload),
    )


def _csv_cell(value: object) -> str:
    text_value = "" if value is None else str(value)
    stripped = text_value.lstrip(" \t\r\n\u0000\u2028\u2029")
    if text_value.startswith(("\t", "\r", "\n")) or (
        stripped.startswith(("=", "+", "-", "@"))
    ):
        return "'" + text_value
    return text_value


def export_applications_csv(
    db: Session,
    owner_id: UUID,
    *,
    search: str | None = None,
    status: str | None = None,
    archived: bool = False,
    employment_type: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    follow_up: FollowUpFilter = "all",
    local_today: date | None = None,
    score_min: float | None = None,
    score_max: float | None = None,
    sort: ApplicationSort = "created_desc",
    include_notes: bool = False,
) -> ExportFile:
    page = list_applications(
        db,
        owner_id,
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
        limit=CSV_EXPORT_LIMIT + 1,
        offset=0,
    )
    if page.total > CSV_EXPORT_LIMIT:
        raise HTTPException(
            413,
            detail={
                "code": "EXPORT_LIMIT",
                "message": f"Export is limited to {CSV_EXPORT_LIMIT} filtered records. Narrow your filters and try again.",
            },
        )
    columns = [
        ("role_title", "Role"),
        ("company", "Company"),
        ("location", "Location"),
        ("employment_type", "Employment type"),
        ("status", "Status"),
        ("applied_date", "Applied date"),
        ("follow_up_date", "Follow-up date"),
        ("compatibility_score", "Compatibility score"),
        ("job_url", "Job URL"),
        ("source_provider_mode", "Analysis source"),
        ("created_at", "Saved at"),
    ]
    if include_notes:
        columns += [("follow_up_note", "Follow-up note"), ("notes", "Notes")]
    buffer = StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow([label for _, label in columns])
    for row in page.items:
        values = []
        for key, _ in columns:
            value = getattr(row, key)
            if isinstance(value, (date, datetime)):
                value = value.isoformat()
            elif isinstance(value, float):
                value = f"{value:.2f}"
            values.append(_csv_cell(value))
        writer.writerow(values)
    return ExportFile(
        filename="applyflow-applications.csv",
        content_type="text/csv; charset=utf-8",
        content=buffer.getvalue(),
        record_count=page.total,
    )
