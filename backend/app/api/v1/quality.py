"""Quality Management System (QMS) APIs: Inspections, Defects, CAPA, and Traceability."""

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, require_permissions
from app.models.auth import User
from app.models.production import ProductionBatch
from app.models.quality import CorrectiveAction, DefectRecord, QualityInspection, QualitySamplingPlan
from app.schemas.quality import (
    CorrectiveActionCreate,
    CorrectiveActionOut,
    CorrectiveActionUpdate,
    DefectRecordCreate,
    DefectRecordOut,
    QualityInspectionCreate,
    QualityInspectionOut,
    SamplingPlanCreate,
    SamplingPlanOut,
)
from app.services.alert_service import emit_notification
from app.services.audit_service import log_audit

router = APIRouter(prefix="/quality", tags=["Quality Management System"])


@router.get("/inspections", response_model=List[QualityInspectionOut])
def list_inspections(
    result: Optional[str] = None,
    batch_id: Optional[int] = None,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = db.query(QualityInspection)
    if result:
        query = query.filter(QualityInspection.result == result)
    if batch_id:
        query = query.filter(QualityInspection.batch_id == batch_id)
    return query.order_by(QualityInspection.inspected_at.desc()).all()


@router.get("/inspections/{inspection_id}", response_model=QualityInspectionOut)
def get_inspection_detail(
    inspection_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    inspection = db.query(QualityInspection).filter(QualityInspection.id == inspection_id).first()
    if not inspection:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quality inspection not found")
    return inspection


@router.post("/inspections", response_model=QualityInspectionOut, status_code=status.HTTP_201_CREATED)
def create_inspection(
    payload: QualityInspectionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("quality:write")),
):
    batch = db.query(ProductionBatch).filter(ProductionBatch.id == payload.batch_id).first()
    if not batch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Production batch not found")
    if payload.passed_count + payload.rejected_count > payload.sample_size:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="passed_count + rejected_count cannot exceed sample_size",
        )

    score = round((payload.passed_count / payload.sample_size) * 100.0, 2)
    result = "passed" if score >= 95.0 else ("conditional" if score >= 85.0 else "failed")
    code = payload.inspection_code or f"QC-{datetime.now(timezone.utc).strftime('%y%m%d')}-{uuid.uuid4().hex[:4].upper()}"

    inspection = QualityInspection(
        inspection_code=code,
        batch_id=payload.batch_id,
        inspector_name=payload.inspector_name,
        sample_size=payload.sample_size,
        passed_count=payload.passed_count,
        rejected_count=payload.rejected_count,
        quality_score=score,
        result=result,
        notes=payload.notes,
    )
    db.add(inspection)
    batch.status = "approved" if result == "passed" else ("quarantined" if result == "failed" else "qc_pending")

    if result == "failed":
        emit_notification(
            db,
            category="quality_failure",
            severity="critical",
            title=f"QC Failure on Batch {batch.batch_number}",
            message=f"Inspection {code} scored {score:.1f}% ({payload.rejected_count} rejected). Batch quarantined.",
            entity_type="production_batch",
            entity_id=str(batch.id),
        )
    log_audit(
        db,
        action="quality_inspection_recorded",
        entity_type="quality_inspection",
        user_id=current_user.id,
        username=current_user.username,
        details={"inspection_code": code, "score": score, "result": result},
    )
    db.commit()
    db.refresh(inspection)
    return inspection


@router.get("/defects", response_model=List[DefectRecordOut])
def list_defects(
    defect_type: Optional[str] = None,
    severity: Optional[str] = None,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = db.query(DefectRecord)
    if defect_type:
        query = query.filter(DefectRecord.defect_type == defect_type)
    if severity:
        query = query.filter(DefectRecord.severity == severity)
    return query.order_by(DefectRecord.created_at.desc()).all()


@router.post("/defects", response_model=DefectRecordOut, status_code=status.HTTP_201_CREATED)
def create_defect_record(
    payload: DefectRecordCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("quality:write")),
):
    if not db.query(QualityInspection).filter(QualityInspection.id == payload.inspection_id).first():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inspection not found")
    defect = DefectRecord(**payload.model_dump())
    db.add(defect)
    log_audit(
        db,
        action="defect_recorded",
        entity_type="defect_record",
        user_id=current_user.id,
        username=current_user.username,
        details={"defect_type": payload.defect_type, "severity": payload.severity},
    )
    db.commit()
    db.refresh(defect)
    return defect


@router.get("/capa", response_model=List[CorrectiveActionOut])
def list_corrective_actions(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = db.query(CorrectiveAction)
    if status_filter:
        query = query.filter(CorrectiveAction.status == status_filter)
    return query.order_by(CorrectiveAction.due_date.asc()).all()


@router.post("/capa", response_model=CorrectiveActionOut, status_code=status.HTTP_201_CREATED)
def create_corrective_action(
    payload: CorrectiveActionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("quality:write")),
):
    if not db.query(DefectRecord).filter(DefectRecord.id == payload.defect_id).first():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Defect record not found")
    capa = CorrectiveAction(**payload.model_dump())
    db.add(capa)
    log_audit(db, action="capa_created", entity_type="corrective_action", user_id=current_user.id, username=current_user.username)
    db.commit()
    db.refresh(capa)
    return capa


@router.patch("/capa/{capa_id}", response_model=CorrectiveActionOut)
def update_corrective_action(
    capa_id: int,
    payload: CorrectiveActionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("quality:write")),
):
    capa = db.query(CorrectiveAction).filter(CorrectiveAction.id == capa_id).first()
    if not capa:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="CAPA record not found")
    capa.status = payload.status
    if payload.verification_notes is not None:
        capa.verification_notes = payload.verification_notes
    if payload.status in ("verified", "closed"):
        capa.completed_at = datetime.now(timezone.utc)
    log_audit(db, action="capa_updated", entity_type="corrective_action", entity_id=capa.id, user_id=current_user.id, username=current_user.username)
    db.commit()
    db.refresh(capa)
    return capa


@router.get("/traceability/{batch_number}")
def trace_batch(
    batch_number: str,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """End-to-end batch traceability: production order, product, inspections, defects, and CAPA."""
    batch = db.query(ProductionBatch).filter(ProductionBatch.batch_number == batch_number).first()
    if not batch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found")
    order = batch.production_order
    inspections = db.query(QualityInspection).filter(QualityInspection.batch_id == batch.id).all()
    defects = []
    capas = []
    for ins in inspections:
        for d in ins.defects:
            defects.append(DefectRecordOut.model_validate(d))
            for c in d.corrective_actions:
                capas.append(CorrectiveActionOut.model_validate(c))
    return {
        "batch_number": batch.batch_number,
        "status": batch.status,
        "quantity_produced": batch.quantity_produced,
        "quantity_rejected": batch.quantity_rejected,
        "raw_material_lot": batch.raw_material_lot,
        "manufactured_at": batch.manufactured_at.isoformat(),
        "production_order": {
            "order_number": order.order_number,
            "product_name": order.product.name if order.product else None,
            "factory_name": order.factory.name if order.factory else None,
        }
        if order
        else None,
        "inspections": [QualityInspectionOut.model_validate(i) for i in inspections],
        "defects": defects,
        "corrective_actions": capas,
    }


@router.get("/summary")
def quality_summary(db: Session = Depends(get_db), _current_user: User = Depends(get_current_user)):
    inspections = db.query(QualityInspection).all()
    defects = db.query(DefectRecord).all()
    total_sampled = sum(i.sample_size for i in inspections)
    total_passed = sum(i.passed_count for i in inspections)
    total_rejected = sum(i.rejected_count for i in inspections)
    by_type = {}
    for d in defects:
        by_type[d.defect_type] = by_type.get(d.defect_type, 0) + d.quantity
    return {
        "total_inspections": len(inspections),
        "overall_pass_rate_pct": round((total_passed / total_sampled) * 100.0, 2) if total_sampled else 100.0,
        "total_rejected_units": total_rejected,
        "avg_quality_score": round(sum(i.quality_score for i in inspections) / len(inspections), 2) if inspections else 100.0,
        "defects_by_type": by_type,
    }


@router.get("/spc")
def quality_spc_analytics(db: Session = Depends(get_db), _current_user: User = Depends(get_current_user)):
    """Compute Statistical Process Control (SPC) limits and Pareto defect rankings."""
    import math

    inspections = db.query(QualityInspection).order_by(QualityInspection.inspected_at.asc()).all()
    scores = [float(i.quality_score) for i in inspections]
    n = len(scores)
    mean_score = sum(scores) / n if n else 100.0
    variance = sum((s - mean_score) ** 2 for s in scores) / max(n - 1, 1) if n > 1 else 0.0
    std_dev = math.sqrt(variance)
    ucl = min(100.0, round(mean_score + 3.0 * std_dev, 2))
    lcl = max(0.0, round(mean_score - 3.0 * std_dev, 2))

    # Lower spec limit of 85% quality score for capability index Cpl
    cpk_estimate = round((mean_score - 85.0) / (3.0 * std_dev), 3) if std_dev > 0 else 2.0
    series = [
        {
            "inspection_code": ins.inspection_code,
            "quality_score": ins.quality_score,
            "result": ins.result,
            "in_control": lcl <= ins.quality_score <= ucl,
            "inspected_at": ins.inspected_at.isoformat(),
        }
        for ins in inspections
    ]

    defects = db.query(DefectRecord).all()
    pareto_map: dict[str, int] = {}
    for d in defects:
        pareto_map[d.defect_type] = pareto_map.get(d.defect_type, 0) + d.quantity
    total_defects = sum(pareto_map.values()) or 1
    pareto = [
        {
            "defect_type": k,
            "quantity": v,
            "share_pct": round((v / total_defects) * 100.0, 2),
        }
        for k, v in sorted(pareto_map.items(), key=lambda kv: -kv[1])
    ]

    return {
        "sample_count": n,
        "mean_score_pct": round(mean_score, 2),
        "std_dev": round(std_dev, 3),
        "ucl_pct": ucl,
        "lcl_pct": lcl,
        "cpk_estimate": cpk_estimate,
        "out_of_control_count": sum(1 for pt in series if not pt["in_control"]),
        "control_series": series,
        "pareto_defects": pareto,
    }


@router.get("/defects/root-causes")
def defect_root_cause_breakdown(db: Session = Depends(get_db), _current_user: User = Depends(get_current_user)):
    """Summarize defect quantities by severity, disposition, and open CAPA action status."""
    defects = db.query(DefectRecord).all()
    capas = db.query(CorrectiveAction).all()
    by_severity: dict[str, int] = {}
    by_disposition: dict[str, int] = {}
    for d in defects:
        by_severity[d.severity] = by_severity.get(d.severity, 0) + d.quantity
        by_disposition[d.disposition] = by_disposition.get(d.disposition, 0) + d.quantity

    open_capas = sum(1 for c in capas if c.status in ("open", "in_progress"))
    closed_capas = sum(1 for c in capas if c.status in ("verified", "closed"))
    return {
        "total_defect_records": len(defects),
        "total_defective_units": sum(d.quantity for d in defects),
        "by_severity": by_severity,
        "by_disposition": by_disposition,
        "open_capa_count": open_capas,
        "closed_capa_count": closed_capas,
    }


@router.get("/sampling-plans", response_model=List[SamplingPlanOut])
def list_sampling_plans(
    active_only: bool = False,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = db.query(QualitySamplingPlan)
    if active_only:
        query = query.filter(QualitySamplingPlan.is_active.is_(True))
    return query.order_by(QualitySamplingPlan.id.asc()).all()


@router.post("/sampling-plans", response_model=SamplingPlanOut, status_code=status.HTTP_201_CREATED)
def create_sampling_plan(
    payload: SamplingPlanCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("quality:write")),
):
    if db.query(QualitySamplingPlan).filter(QualitySamplingPlan.plan_code == payload.plan_code).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Sampling plan code already exists")
    plan = QualitySamplingPlan(**payload.model_dump())
    db.add(plan)
    log_audit(
        db,
        action="sampling_plan_created",
        entity_type="quality_sampling_plan",
        user_id=current_user.id,
        username=current_user.username,
        details={"plan_code": payload.plan_code, "aql": payload.aql_limit_pct},
    )
    db.commit()
    db.refresh(plan)
    return plan


@router.get("/sampling-plans/calculate")
def calculate_aql_sample(
    lot_size: int = Query(ge=1),
    aql_pct: float = Query(default=1.5, gt=0.0, le=20.0),
    sample_ratio_pct: float = Query(default=5.0, gt=0.0, le=100.0),
    min_sample_size: int = Query(default=10, ge=1),
    _current_user: User = Depends(get_current_user),
):
    """Compute recommended sample size, acceptance count, and rejection count for a production lot."""
    import math

    computed = max(min_sample_size, math.ceil(lot_size * (sample_ratio_pct / 100.0)))
    sample_size = min(lot_size, computed)
    accept_max = math.floor(sample_size * (aql_pct / 100.0))
    return {
        "lot_size": lot_size,
        "aql_pct": aql_pct,
        "recommended_sample_size": sample_size,
        "accept_number": accept_max,
        "reject_number": accept_max + 1,
    }
