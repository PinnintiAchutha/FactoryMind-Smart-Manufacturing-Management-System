"""Supply Chain Shipments & ASN Tracking APIs."""

from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.security import get_current_user, require_permissions
from app.models.auth import User
from app.models.logistics import Shipment
from app.schemas.logistics import (
    ShipmentCreate,
    ShipmentEventCreate,
    ShipmentOnTimeAnalytics,
    ShipmentOut,
)
from app.services.audit_service import log_audit
from app.services.logistics_service import (
    add_shipment_event,
    compute_on_time_analytics,
    create_shipment,
    mark_shipment_delivered,
)

router = APIRouter(prefix="/shipments", tags=["Logistics & Shipments"])


@router.get("", response_model=List[ShipmentOut])
def list_shipments(
    direction: Optional[str] = None,
    shipment_status: Optional[str] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = db.query(Shipment).options(joinedload(Shipment.events))
    if direction:
        query = query.filter(Shipment.direction == direction)
    if shipment_status:
        query = query.filter(Shipment.status == shipment_status)
    return query.order_by(Shipment.id.desc()).all()


@router.post("", response_model=ShipmentOut, status_code=status.HTTP_201_CREATED)
def create_shipment_endpoint(
    payload: ShipmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("inventory:write")),
):
    shipment = create_shipment(db, payload)
    log_audit(
        db,
        action="create",
        entity_type="shipment",
        entity_id=shipment.id,
        user_id=current_user.id,
        username=current_user.username,
        details={"shipment_number": shipment.shipment_number, "carrier": shipment.carrier},
    )
    db.commit()
    return db.query(Shipment).options(joinedload(Shipment.events)).filter(Shipment.id == shipment.id).first()


@router.post("/{shipment_id}/events", response_model=ShipmentOut)
def record_shipment_event(
    shipment_id: int,
    payload: ShipmentEventCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("inventory:write")),
):
    shipment = add_shipment_event(db, shipment_id, payload)
    log_audit(
        db,
        action="track",
        entity_type="shipment",
        entity_id=shipment.id,
        user_id=current_user.id,
        username=current_user.username,
        details={"status": payload.event_status, "location": payload.location},
    )
    db.commit()
    return db.query(Shipment).options(joinedload(Shipment.events)).filter(Shipment.id == shipment.id).first()


@router.patch("/{shipment_id}/deliver", response_model=ShipmentOut)
def deliver_shipment(
    shipment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("inventory:write")),
):
    shipment = mark_shipment_delivered(db, shipment_id)
    log_audit(
        db,
        action="deliver",
        entity_type="shipment",
        entity_id=shipment.id,
        user_id=current_user.id,
        username=current_user.username,
        details={"shipment_number": shipment.shipment_number},
    )
    db.commit()
    return db.query(Shipment).options(joinedload(Shipment.events)).filter(Shipment.id == shipment.id).first()


@router.get("/analytics/on-time", response_model=ShipmentOnTimeAnalytics)
def get_shipment_analytics(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    return compute_on_time_analytics(db)


@router.get("/delayed", response_model=List[ShipmentOut])
def list_delayed_shipments(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Return active shipments that are marked delayed or past their expected arrival ETA."""
    now_utc = datetime.now(timezone.utc)
    active = (
        db.query(Shipment)
        .options(joinedload(Shipment.events))
        .filter(~Shipment.status.in_(["delivered", "cancelled"]))
        .order_by(Shipment.expected_arrival.asc())
        .all()
    )
    delayed: List[Shipment] = []
    for row in active:
        eta = (
            row.expected_arrival.replace(tzinfo=timezone.utc)
            if row.expected_arrival.tzinfo is None
            else row.expected_arrival
        )
        if row.status == "delayed" or eta < now_utc:
            delayed.append(row)
    return delayed
