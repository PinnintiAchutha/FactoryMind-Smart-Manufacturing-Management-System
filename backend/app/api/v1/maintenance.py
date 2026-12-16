"""Maintenance & Predictive Maintenance Management APIs."""

from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, require_permissions
from app.models.auth import User
from app.models.machines import Machine, MaintenanceRecord, SparePart, SparePartUsage
from app.schemas.machines import (
    MaintenanceCreate,
    MaintenanceOut,
    MaintenanceUpdate,
    SparePartCreate,
    SparePartOut,
    SparePartUsageCreate,
    SparePartUsageOut,
)
from app.services.audit_service import log_audit

router = APIRouter(prefix="/maintenance", tags=["Maintenance & Predictive Care"])


@router.get("", response_model=List[MaintenanceOut])
def list_maintenance_records(
    machine_id: Optional[int] = None,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    maintenance_type: Optional[str] = None,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = db.query(MaintenanceRecord)
    if machine_id:
        query = query.filter(MaintenanceRecord.machine_id == machine_id)
    if status_filter:
        query = query.filter(MaintenanceRecord.status == status_filter)
    if maintenance_type:
        query = query.filter(MaintenanceRecord.maintenance_type == maintenance_type)
    return query.order_by(MaintenanceRecord.scheduled_date.desc()).all()


@router.post("", response_model=MaintenanceOut, status_code=status.HTTP_201_CREATED)
def create_maintenance_record(
    payload: MaintenanceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("maintenance:write")),
):
    machine = db.query(Machine).filter(Machine.id == payload.machine_id).first()
    if not machine:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Machine not found")
    record = MaintenanceRecord(**payload.model_dump())
    db.add(record)
    if payload.priority == "critical":
        machine.status = "maintenance"
    log_audit(
        db,
        action="maintenance_scheduled",
        entity_type="maintenance_record",
        user_id=current_user.id,
        username=current_user.username,
        details={"machine_id": machine.id, "type": payload.maintenance_type},
    )
    db.commit()
    db.refresh(record)
    return record


@router.patch("/{record_id}", response_model=MaintenanceOut)
def update_maintenance_record(
    record_id: int,
    payload: MaintenanceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("maintenance:write")),
):
    record = db.query(MaintenanceRecord).filter(MaintenanceRecord.id == record_id).first()
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Maintenance record not found")
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(record, k, v)
    if record.status == "completed" and record.completed_at is None:
        record.completed_at = datetime.now(timezone.utc)
        machine = db.query(Machine).filter(Machine.id == record.machine_id).first()
        if machine:
            machine.status = "running"
            machine.health_score = min(100.0, round(machine.health_score + 18.0, 1))
            machine.failure_risk_level = "low"
            machine.last_maintenance_at = record.completed_at
    log_audit(
        db,
        action="maintenance_updated",
        entity_type="maintenance_record",
        entity_id=record.id,
        user_id=current_user.id,
        username=current_user.username,
        details=data,
    )
    db.commit()
    db.refresh(record)
    return record


@router.get("/recommendations")
def maintenance_recommendations(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Generate preventive maintenance recommendations based on health score, operating hours, and failure history."""
    machines = db.query(Machine).all()
    recommendations = []
    for m in machines:
        history_count = len([r for r in m.maintenance_records if r.maintenance_type in ("corrective", "emergency")])
        if m.health_score < 80.0 or m.failure_risk_level in ("medium", "high", "critical") or m.operating_hours > 3000:
            urgency = "immediate" if m.health_score < 60.0 or m.failure_risk_level == "critical" else "scheduled"
            recommendations.append(
                {
                    "machine_id": m.id,
                    "machine_code": m.machine_code,
                    "machine_name": m.name,
                    "health_score": m.health_score,
                    "failure_risk_level": m.failure_risk_level,
                    "operating_hours": m.operating_hours,
                    "prior_corrective_events": history_count,
                    "urgency": urgency,
                    "recommendation": (
                        f"Perform bearing lubrication, spindle alignment, and thermal sensor calibration on {m.machine_code}."
                        if urgency == "immediate"
                        else f"Schedule routine preventive inspection for {m.machine_code} within 7 days."
                    ),
                }
            )
    return {"items": sorted(recommendations, key=lambda r: r["health_score"])}


@router.get("/analytics/costs")
def maintenance_cost_analytics(db: Session = Depends(get_db), _current_user: User = Depends(get_current_user)):
    """Aggregate maintenance spend, ticket volume, and downtime hours by maintenance category."""
    records = db.query(MaintenanceRecord).all()
    by_type = {}
    for mtype in ("preventive", "predictive", "corrective", "emergency"):
        matching = [r for r in records if r.maintenance_type == mtype]
        by_type[mtype] = {
            "count": len(matching),
            "total_cost_usd": round(sum(r.cost for r in matching), 2),
            "total_downtime_hours": round(sum(r.downtime_hours for r in matching), 2),
        }
    return {
        "total_tickets": len(records),
        "total_cost_usd": round(sum(r.cost for r in records), 2),
        "open_tickets": sum(1 for r in records if r.status in ("scheduled", "in_progress")),
        "by_type": by_type,
    }


@router.get("/spare-parts", response_model=List[SparePartOut])
def list_spare_parts(
    low_stock_only: bool = False,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = db.query(SparePart)
    if low_stock_only:
        query = query.filter(SparePart.quantity_on_hand <= SparePart.reorder_point)
    return query.order_by(SparePart.id.asc()).all()


@router.get("/spare-parts/alerts")
def spare_part_reorder_alerts(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Return spare parts at or below reorder threshold with recommended restock quantities and cost."""
    low_parts = (
        db.query(SparePart)
        .filter(SparePart.quantity_on_hand <= SparePart.reorder_point)
        .order_by(SparePart.quantity_on_hand.asc(), SparePart.id.asc())
        .all()
    )
    items = []
    total_estimated_cost = 0.0
    for p in low_parts:
        deficit = max(0, p.reorder_point - p.quantity_on_hand)
        recommended_qty = max(1, (p.reorder_point * 2) - p.quantity_on_hand)
        est_cost = round(recommended_qty * p.unit_cost_usd, 2)
        total_estimated_cost = round(total_estimated_cost + est_cost, 2)
        items.append(
            {
                "id": p.id,
                "part_number": p.part_number,
                "name": p.name,
                "compatible_machine_type": p.compatible_machine_type,
                "quantity_on_hand": p.quantity_on_hand,
                "reorder_point": p.reorder_point,
                "deficit": deficit,
                "recommended_order_qty": recommended_qty,
                "unit_cost_usd": p.unit_cost_usd,
                "estimated_restock_cost_usd": est_cost,
            }
        )
    return {
        "alert_count": len(items),
        "total_estimated_restock_cost_usd": total_estimated_cost,
        "items": items,
    }


@router.post("/spare-parts", response_model=SparePartOut, status_code=status.HTTP_201_CREATED)
def create_spare_part(
    payload: SparePartCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("maintenance:write")),
):
    if db.query(SparePart).filter(SparePart.part_number == payload.part_number).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Spare part number already exists")
    part = SparePart(**payload.model_dump())
    db.add(part)
    log_audit(
        db,
        action="spare_part_created",
        entity_type="spare_part",
        user_id=current_user.id,
        username=current_user.username,
        details={"part_number": payload.part_number, "qty": payload.quantity_on_hand},
    )
    db.commit()
    db.refresh(part)
    return part


@router.post("/{record_id}/parts-used", response_model=SparePartUsageOut, status_code=status.HTTP_201_CREATED)
def consume_spare_part(
    record_id: int,
    payload: SparePartUsageCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("maintenance:write")),
):
    record = db.query(MaintenanceRecord).filter(MaintenanceRecord.id == record_id).first()
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Maintenance record not found")
    part = db.query(SparePart).filter(SparePart.id == payload.spare_part_id).first()
    if not part:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Spare part not found")
    if part.quantity_on_hand < payload.quantity_used:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Insufficient spare part stock")

    part.quantity_on_hand -= payload.quantity_used
    total_cost = round(part.unit_cost_usd * payload.quantity_used, 2)
    record.cost = round(record.cost + total_cost, 2)
    usage = SparePartUsage(
        maintenance_record_id=record.id,
        spare_part_id=part.id,
        quantity_used=payload.quantity_used,
        total_cost_usd=total_cost,
    )
    db.add(usage)
    log_audit(
        db,
        action="spare_part_consumed",
        entity_type="maintenance_record",
        entity_id=record.id,
        user_id=current_user.id,
        username=current_user.username,
        details={"part_number": part.part_number, "qty": payload.quantity_used, "cost": total_cost},
    )
    db.commit()
    db.refresh(usage)
    return usage


@router.get("/analytics/mtbf")
def maintenance_mtbf_analytics(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Compute per-machine Mean Time Between Failures (MTBF) and Mean Time To Repair (MTTR)."""
    machines = db.query(Machine).order_by(Machine.id.asc()).all()
    items = []
    for m in machines:
        failures = [r for r in m.maintenance_records if r.maintenance_type in ("corrective", "emergency")]
        failure_count = len(failures)
        mtbf_hours = round(m.operating_hours / failure_count, 2) if failure_count > 0 else round(m.operating_hours, 2)
        downtime_sum = sum(r.downtime_hours for r in failures)
        mttr_hours = round(downtime_sum / failure_count, 2) if failure_count > 0 else 0.0
        items.append(
            {
                "machine_id": m.id,
                "machine_code": m.machine_code,
                "machine_name": m.name,
                "operating_hours": m.operating_hours,
                "failure_events": failure_count,
                "mtbf_hours": mtbf_hours,
                "mttr_hours": mttr_hours,
            }
        )
    return {"items": items}
