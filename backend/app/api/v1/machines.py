"""Machine & Equipment Management, Sensor Telemetry, and Downtime APIs."""

from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, require_permissions
from app.core.websocket import ws_manager
from app.models.auth import User
from app.models.machines import CalibrationRecord, DowntimeRecord, Machine, MachineSensorReading
from app.schemas.machines import (
    CalibrationCreate,
    CalibrationOut,
    DowntimeCreate,
    DowntimeOut,
    MachineCreate,
    MachineOut,
    MachineUpdate,
    SensorReadingCreate,
    SensorReadingOut,
)
from app.services.audit_service import log_audit

router = APIRouter(prefix="/machines", tags=["Machines & Equipment"])


@router.get("", response_model=List[MachineOut])
def list_machines(
    factory_id: Optional[int] = None,
    department_id: Optional[int] = None,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    risk_level: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = db.query(Machine)
    if factory_id:
        query = query.filter(Machine.factory_id == factory_id)
    if department_id:
        query = query.filter(Machine.department_id == department_id)
    if status_filter:
        query = query.filter(Machine.status == status_filter)
    if risk_level:
        query = query.filter(Machine.failure_risk_level == risk_level)
    if search:
        like = f"%{search}%"
        query = query.filter((Machine.machine_code.ilike(like)) | (Machine.name.ilike(like)))
    return query.order_by(Machine.id.asc()).all()


@router.post("", response_model=MachineOut, status_code=status.HTTP_201_CREATED)
def create_machine(
    payload: MachineCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("machines:write")),
):
    if db.query(Machine).filter((Machine.machine_code == payload.machine_code) | (Machine.serial_number == payload.serial_number)).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Machine code or serial number already exists")
    machine = Machine(**payload.model_dump())
    db.add(machine)
    db.flush()
    log_audit(
        db,
        action="machine_registered",
        entity_type="machine",
        entity_id=machine.id,
        user_id=current_user.id,
        username=current_user.username,
        details={"machine_code": machine.machine_code},
    )
    db.commit()
    db.refresh(machine)
    return machine


@router.get("/{machine_id}", response_model=MachineOut)
def get_machine(
    machine_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    machine = db.query(Machine).filter(Machine.id == machine_id).first()
    if not machine:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Machine not found")
    return machine


@router.patch("/{machine_id}", response_model=MachineOut)
def update_machine(
    machine_id: int,
    payload: MachineUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("machines:write")),
):
    machine = db.query(Machine).filter(Machine.id == machine_id).first()
    if not machine:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Machine not found")
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(machine, k, v)
    log_audit(
        db,
        action="machine_updated",
        entity_type="machine",
        entity_id=machine.id,
        user_id=current_user.id,
        username=current_user.username,
        details=data,
    )
    db.commit()
    db.refresh(machine)
    ws_manager.broadcast_sync(
        "machine_status",
        {"machine_id": machine.id, "machine_code": machine.machine_code, "status": machine.status, "health_score": machine.health_score},
    )
    return machine


@router.get("/{machine_id}/sensors", response_model=List[SensorReadingOut])
def get_machine_sensors(
    machine_id: int,
    limit: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    return (
        db.query(MachineSensorReading)
        .filter(MachineSensorReading.machine_id == machine_id)
        .order_by(MachineSensorReading.recorded_at.desc())
        .limit(limit)
        .all()
    )


@router.post("/sensors", response_model=SensorReadingOut, status_code=status.HTTP_201_CREATED)
def ingest_sensor_reading(
    payload: SensorReadingCreate,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_permissions("machines:write")),
):
    machine = db.query(Machine).filter(Machine.id == payload.machine_id).first()
    if not machine:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Machine not found")

    is_anomaly = payload.temperature_c > 90.0 or payload.vibration_mm_s > 6.5 or payload.pressure_bar > 10.5
    reading = MachineSensorReading(**payload.model_dump(), anomaly_flag=is_anomaly, recorded_at=datetime.now(timezone.utc))
    db.add(reading)

    if is_anomaly:
        machine.health_score = max(25.0, round(machine.health_score - 6.0, 1))
        machine.failure_risk_level = "critical" if machine.health_score < 55.0 else "high"
    db.commit()
    db.refresh(reading)
    ws_manager.broadcast_sync(
        "sensor_telemetry",
        {
            "machine_id": machine.id,
            "machine_code": machine.machine_code,
            "temperature_c": reading.temperature_c,
            "vibration_mm_s": reading.vibration_mm_s,
            "anomaly": is_anomaly,
        },
    )
    return reading


@router.get("/{machine_id}/downtime", response_model=List[DowntimeOut])
def list_machine_downtime(
    machine_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    return (
        db.query(DowntimeRecord)
        .filter(DowntimeRecord.machine_id == machine_id)
        .order_by(DowntimeRecord.started_at.desc())
        .all()
    )


@router.post("/downtime", response_model=DowntimeOut, status_code=status.HTTP_201_CREATED)
def log_downtime(
    payload: DowntimeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("machines:write")),
):
    machine = db.query(Machine).filter(Machine.id == payload.machine_id).first()
    if not machine:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Machine not found")
    record = DowntimeRecord(**payload.model_dump())
    db.add(record)
    if payload.ended_at is None:
        machine.status = "down"
    log_audit(
        db,
        action="machine_downtime_logged",
        entity_type="machine",
        entity_id=machine.id,
        user_id=current_user.id,
        username=current_user.username,
        details={"category": payload.category, "duration_minutes": payload.duration_minutes},
    )
    db.commit()
    db.refresh(record)
    return record


@router.get("/analytics/utilization")
def machine_utilization_analytics(
    factory_id: Optional[int] = None,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Return machine-level utilization, operating hours, downtime minutes, and health scores."""
    query = db.query(Machine)
    if factory_id:
        query = query.filter(Machine.factory_id == factory_id)
    machines = query.all()
    items = []
    for m in machines:
        dt_mins = sum(d.duration_minutes for d in m.downtime_records)
        items.append(
            {
                "machine_id": m.id,
                "machine_code": m.machine_code,
                "name": m.name,
                "machine_type": m.machine_type,
                "status": m.status,
                "utilization_pct": m.utilization_pct,
                "operating_hours": m.operating_hours,
                "health_score": m.health_score,
                "failure_risk_level": m.failure_risk_level,
                "total_downtime_minutes": round(dt_mins, 1),
            }
        )
    return {"items": items}


@router.get("/analytics/health-ranking")
def machine_health_ranking(db: Session = Depends(get_db), _current_user: User = Depends(get_current_user)):
    """Rank machines from lowest to highest health score with anomaly and downtime counts."""
    machines = db.query(Machine).order_by(Machine.health_score.asc()).all()
    ranked = []
    for idx, m in enumerate(machines, start=1):
        anomalies = sum(1 for s in m.sensor_readings if s.anomaly_flag)
        dt_mins = round(sum(d.duration_minutes for d in m.downtime_records), 1)
        ranked.append(
            {
                "priority_rank": idx,
                "machine_id": m.id,
                "machine_code": m.machine_code,
                "name": m.name,
                "status": m.status,
                "health_score": m.health_score,
                "failure_risk_level": m.failure_risk_level,
                "anomaly_count": anomalies,
                "total_downtime_minutes": dt_mins,
            }
        )
    return {"items": ranked}


@router.get("/sensors/anomalies", response_model=List[SensorReadingOut])
def list_anomalous_sensor_readings(
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Return recent anomalous IoT sensor readings across all factory machines."""
    return (
        db.query(MachineSensorReading)
        .filter(MachineSensorReading.anomaly_flag.is_(True))
        .order_by(MachineSensorReading.recorded_at.desc())
        .limit(limit)
        .all()
    )


@router.get("/{machine_id}/calibrations", response_model=List[CalibrationOut])
def list_machine_calibrations(
    machine_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    if not db.query(Machine).filter(Machine.id == machine_id).first():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Machine not found")
    return (
        db.query(CalibrationRecord)
        .filter(CalibrationRecord.machine_id == machine_id)
        .order_by(CalibrationRecord.calibrated_at.desc())
        .all()
    )


@router.post("/{machine_id}/calibrations", response_model=CalibrationOut, status_code=status.HTTP_201_CREATED)
def log_machine_calibration(
    machine_id: int,
    payload: CalibrationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("machines:write")),
):
    machine = db.query(Machine).filter(Machine.id == machine_id).first()
    if not machine:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Machine not found")
    record = CalibrationRecord(machine_id=machine_id, **payload.model_dump())
    db.add(record)
    if not payload.passed:
        machine.failure_risk_level = "high"
    log_audit(
        db,
        action="machine_calibrated",
        entity_type="calibration_record",
        user_id=current_user.id,
        username=current_user.username,
        details={"machine_id": machine_id, "passed": payload.passed, "deviation_pct": payload.deviation_pct},
    )
    db.commit()
    db.refresh(record)
    return record


@router.get("/calibrations/overdue", response_model=List[CalibrationOut])
def list_overdue_calibrations(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    now = datetime.now(timezone.utc)
    return (
        db.query(CalibrationRecord)
        .filter((CalibrationRecord.due_date < now) | (CalibrationRecord.passed.is_(False)))
        .order_by(CalibrationRecord.due_date.asc())
        .all()
    )


@router.get("/analytics/maintenance-due")
def list_machines_due_for_maintenance(
    health_threshold: float = Query(65.0, ge=0.0, le=100.0),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Identify machines overdue for scheduled maintenance or below acceptable health/risk thresholds."""
    now = datetime.now(timezone.utc)
    machines = db.query(Machine).order_by(Machine.health_score.asc()).all()
    due_list = []
    for m in machines:
        next_due = (
            m.next_maintenance_due.replace(tzinfo=timezone.utc)
            if m.next_maintenance_due and m.next_maintenance_due.tzinfo is None
            else m.next_maintenance_due
        )
        overdue = bool(next_due and next_due <= now)
        degraded = m.health_score < health_threshold or m.failure_risk_level in ("high", "critical")
        if overdue or degraded:
            due_list.append(
                {
                    "machine_id": m.id,
                    "machine_code": m.machine_code,
                    "name": m.name,
                    "health_score": m.health_score,
                    "failure_risk_level": m.failure_risk_level,
                    "overdue_schedule": overdue,
                    "next_maintenance_due": next_due.isoformat() if next_due else None,
                }
            )
    return {"due_count": len(due_list), "items": due_list}
