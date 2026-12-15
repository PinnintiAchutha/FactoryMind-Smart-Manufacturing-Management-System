"""Manufacturing Dashboard & KPI APIs."""

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.auth import User
from app.models.intelligence import Notification
from app.models.machines import Machine
from app.models.production import ProductionOrder
from app.services.analytics_service import (
    compute_dashboard_summary,
    compute_oee_shift_breakdown,
    compute_plant_health_matrix,
    identify_bottlenecks,
)

router = APIRouter(prefix="/dashboard", tags=["Manufacturing Dashboard"])


@router.get("/summary")
def get_dashboard_summary(
    factory_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Return executive KPIs, OEE breakdown, factory performance, and alert counts."""
    summary = compute_dashboard_summary(db, factory_id=factory_id)
    unread_alerts = db.query(Notification).filter(Notification.is_read.is_(False)).count()
    recent_orders = db.query(ProductionOrder).order_by(ProductionOrder.created_at.desc()).limit(6).all()
    at_risk_machines = (
        db.query(Machine)
        .filter(Machine.failure_risk_level.in_(["high", "critical"]) | (Machine.status == "down"))
        .limit(6)
        .all()
    )
    summary["unread_alerts"] = unread_alerts
    summary["recent_orders"] = [
        {
            "id": o.id,
            "order_number": o.order_number,
            "product_name": o.product.name if o.product else f"Product #{o.product_id}",
            "target_quantity": o.target_quantity,
            "completed_quantity": o.completed_quantity,
            "status": o.status,
            "priority": o.priority,
            "due_date": o.due_date.isoformat(),
        }
        for o in recent_orders
    ]
    summary["at_risk_machines"] = [
        {
            "id": m.id,
            "machine_code": m.machine_code,
            "name": m.name,
            "status": m.status,
            "health_score": m.health_score,
            "failure_risk_level": m.failure_risk_level,
        }
        for m in at_risk_machines
    ]
    return summary


@router.get("/bottlenecks")
def get_bottlenecks(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Return real-time operational bottlenecks and recommendations."""
    return identify_bottlenecks(db)


@router.get("/health-matrix")
def get_plant_health_matrix(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Return multi-factory operational readiness and maintenance pressure matrix."""
    return compute_plant_health_matrix(db)


@router.get("/oee-breakdown")
def get_oee_shift_breakdown(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Return scheduled production volume and utilization load across shifts."""
    return compute_oee_shift_breakdown(db)
