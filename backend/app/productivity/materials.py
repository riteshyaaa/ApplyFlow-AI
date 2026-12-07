from collections import defaultdict
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.database.processing_models import GeneratedMaterial
from backend.app.database.productivity_models import GeneratedMaterialVersion
from backend.app.database.workflow_models import WorkflowRun
from backend.app.productivity.schemas import MaterialVersionPage, MaterialVersionView


def _not_found() -> HTTPException:
    return HTTPException(
        404, detail={"code": "NOT_FOUND", "message": "Generated material not found."}
    )


def _stale() -> HTTPException:
    return HTTPException(
        409,
        detail={
            "code": "STALE_MATERIAL",
            "message": "This material changed in another view. Reload it before saving.",
        },
    )


def _owned_material(
    db: Session,
    owner_id: UUID,
    run_id: UUID,
    material_id: UUID,
    *,
    lock: bool = False,
) -> GeneratedMaterial:
    query = (
        select(GeneratedMaterial)
        .join(WorkflowRun, WorkflowRun.id == GeneratedMaterial.run_id)
        .where(
            GeneratedMaterial.id == material_id,
            GeneratedMaterial.run_id == run_id,
            WorkflowRun.owner_id == owner_id,
            WorkflowRun.workflow_type == "resume_analysis",
            WorkflowRun.status == "COMPLETED",
        )
    )
    if lock:
        query = query.with_for_update(of=GeneratedMaterial)
    material = db.scalar(query)
    if material is None:
        raise _not_found()
    return material


def _view(
    material: GeneratedMaterial,
    versions: list[GeneratedMaterialVersion],
) -> MaterialVersionView:
    latest = versions[-1] if versions else None
    return MaterialVersionView(
        id=material.id,
        run_id=material.run_id,
        material_type=material.material_type,
        original_content=material.content,
        content=latest.content if latest else material.content,
        revision=latest.revision if latest else 1,
        is_edited=bool(latest and not latest.is_reset),
        updated_at=latest.created_at if latest else None,
        version_count=1 + len(versions),
    )


def list_material_versions(
    db: Session, owner_id: UUID, run_id: UUID
) -> MaterialVersionPage:
    run = db.scalar(
        select(WorkflowRun.id).where(
            WorkflowRun.id == run_id,
            WorkflowRun.owner_id == owner_id,
            WorkflowRun.workflow_type == "resume_analysis",
            WorkflowRun.status == "COMPLETED",
        )
    )
    if run is None:
        raise _not_found()
    materials = list(
        db.scalars(
            select(GeneratedMaterial)
            .where(GeneratedMaterial.run_id == run_id)
            .order_by(GeneratedMaterial.material_type.asc(), GeneratedMaterial.id.asc())
        )
    )
    ids = [material.id for material in materials]
    version_map: dict[UUID, list[GeneratedMaterialVersion]] = defaultdict(list)
    if ids:
        versions = list(
            db.scalars(
                select(GeneratedMaterialVersion)
                .where(
                    GeneratedMaterialVersion.owner_id == owner_id,
                    GeneratedMaterialVersion.generated_material_id.in_(ids),
                )
                .order_by(
                    GeneratedMaterialVersion.generated_material_id.asc(),
                    GeneratedMaterialVersion.revision.asc(),
                )
            )
        )
        for version in versions:
            version_map[version.generated_material_id].append(version)
    return MaterialVersionPage(
        items=[_view(material, version_map[material.id]) for material in materials]
    )


def _latest_version(
    db: Session, owner_id: UUID, material_id: UUID
) -> GeneratedMaterialVersion | None:
    return db.scalar(
        select(GeneratedMaterialVersion)
        .where(
            GeneratedMaterialVersion.owner_id == owner_id,
            GeneratedMaterialVersion.generated_material_id == material_id,
        )
        .order_by(GeneratedMaterialVersion.revision.desc())
        .limit(1)
        .with_for_update()
    )


def save_material_version(
    db: Session,
    owner_id: UUID,
    run_id: UUID,
    material_id: UUID,
    expected_revision: int,
    content: str,
) -> MaterialVersionView:
    material = _owned_material(db, owner_id, run_id, material_id, lock=True)
    latest = _latest_version(db, owner_id, material_id)
    current_revision = latest.revision if latest else 1
    if current_revision != expected_revision:
        raise _stale()
    version = GeneratedMaterialVersion(
        generated_material_id=material_id,
        owner_id=owner_id,
        revision=current_revision + 1,
        content=content,
        is_reset=False,
    )
    db.add(version)
    db.commit()
    db.refresh(version)
    all_versions = list(
        db.scalars(
            select(GeneratedMaterialVersion)
            .where(
                GeneratedMaterialVersion.owner_id == owner_id,
                GeneratedMaterialVersion.generated_material_id == material_id,
            )
            .order_by(GeneratedMaterialVersion.revision.asc())
        )
    )
    return _view(material, all_versions)


def reset_material_version(
    db: Session,
    owner_id: UUID,
    run_id: UUID,
    material_id: UUID,
    expected_revision: int,
) -> MaterialVersionView:
    material = _owned_material(db, owner_id, run_id, material_id, lock=True)
    latest = _latest_version(db, owner_id, material_id)
    current_revision = latest.revision if latest else 1
    if current_revision != expected_revision:
        raise _stale()
    version = GeneratedMaterialVersion(
        generated_material_id=material_id,
        owner_id=owner_id,
        revision=current_revision + 1,
        content=material.content,
        is_reset=True,
    )
    db.add(version)
    db.commit()
    db.refresh(version)
    all_versions = list(
        db.scalars(
            select(GeneratedMaterialVersion)
            .where(
                GeneratedMaterialVersion.owner_id == owner_id,
                GeneratedMaterialVersion.generated_material_id == material_id,
            )
            .order_by(GeneratedMaterialVersion.revision.asc())
        )
    )
    return _view(material, all_versions)
