"""Service layer for supply-chain shipments, ASN events, and delivery SLA metrics."""

import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.models.customers import CustomerOrder
from app.models.inventory import PurchaseOrder, Warehouse
from app.models.logistics import Shipment, ShipmentEvent
from app.schemas.logistics import ShipmentCreate, ShipmentEventCreate, ShipmentOnTimeAnalytics


def create_shipment(db: Session, payload: ShipmentCreate) -> Shipment:
    """Validate linked entities and persist a new shipment record."""
    if not db.query(Warehouse).filter(Warehouse.id == payload.warehouse_id).first():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Warehouse not found")
    if payload.customer_order_id and not db.query(CustomerOrder).filter(CustomerOrder.id == payload.customer_order_id).first():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer order not found")
    if payload.purchase_order_id and not db.query(PurchaseOrder).filter(PurchaseOrder.id == payload.purchase_order_id).first():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Purchase order not found")

    code = f"SHP-{datetime.now(timezone.utc).strftime('%y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    shipment = Shipment(
        shipment_number=code,
        direction=payload.direction,
        customer_order_id=payload.customer_order_id,
        purchase_order_id=payload.purchase_order_id,
        warehouse_id=payload.warehouse_id,
        carrier=payload.carrier,
        tracking_code=payload.tracking_code,
        status="packed",
        freight_cost_usd=payload.freight_cost_usd,
        weight_kg=payload.weight_kg,
        expected_arrival=payload.expected_arrival,
        notes=payload.notes,
    )
    db.add(shipment)
    db.flush()
    db.add(
        ShipmentEvent(
            shipment_id=shipment.id,
            location=f"Warehouse #{payload.warehouse_id}",
            event_status="packed",
            details="ASN generated and staged for carrier pickup",
        )
    )
    db.flush()
    return shipment


def add_shipment_event(db: Session, shipment_id: int, payload: ShipmentEventCreate) -> Shipment:
    """Append a transit checkpoint event and transition shipment status when applicable."""
    shipment = db.query(Shipment).options(joinedload(Shipment.events)).filter(Shipment.id == shipment_id).first()
    if not shipment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shipment not found")

    db.add(
        ShipmentEvent(
            shipment_id=shipment.id,
            location=payload.location,
            event_status=payload.event_status,
            details=payload.details,
        )
    )
    if payload.event_status in {"in_transit", "departed", "out_for_delivery"}:
        shipment.status = "in_transit"
        if shipment.dispatched_at is None:
            shipment.dispatched_at = datetime.now(timezone.utc)
    elif payload.event_status == "delayed":
        shipment.status = "delayed"
    db.flush()
    db.refresh(shipment)
    return shipment


def mark_shipment_delivered(db: Session, shipment_id: int, delivered_at: Optional[datetime] = None) -> Shipment:
    """Complete delivery of a shipment and sync linked customer order if outbound."""
    shipment = db.query(Shipment).options(joinedload(Shipment.events)).filter(Shipment.id == shipment_id).first()
    if not shipment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shipment not found")

    ts = delivered_at or datetime.now(timezone.utc)
    shipment.status = "delivered"
    shipment.delivered_at = ts
    if shipment.dispatched_at is None:
        shipment.dispatched_at = ts

    db.add(
        ShipmentEvent(
            shipment_id=shipment.id,
            location="Destination",
            event_status="delivered",
            details="Proof of delivery recorded",
            occurred_at=ts,
        )
    )
    if shipment.customer_order_id:
        co = db.query(CustomerOrder).filter(CustomerOrder.id == shipment.customer_order_id).first()
        if co and co.status != "delivered":
            co.status = "delivered"
            co.delivered_at = ts
    db.flush()
    db.refresh(shipment)
    return shipment


def compute_on_time_analytics(db: Session) -> ShipmentOnTimeAnalytics:
    """Compute fleet-wide shipment SLA on-time percentage and freight spend."""
    rows = db.query(Shipment).all()
    total = len(rows)
    delivered = [r for r in rows if r.status == "delivered"]
    in_transit = sum(1 for r in rows if r.status == "in_transit")
    delayed = sum(1 for r in rows if r.status == "delayed")
    on_time = 0
    for r in delivered:
        eta = r.expected_arrival.replace(tzinfo=timezone.utc) if r.expected_arrival.tzinfo is None else r.expected_arrival
        deliv = (
            r.delivered_at.replace(tzinfo=timezone.utc)
            if r.delivered_at and r.delivered_at.tzinfo is None
            else r.delivered_at
        )
        if deliv and deliv <= eta:
            on_time += 1
    rate = round((on_time / len(delivered)) * 100.0, 2) if delivered else 100.0
    freight = round(sum(r.freight_cost_usd for r in rows), 2)
    return ShipmentOnTimeAnalytics(
        total_shipments=total,
        delivered_count=len(delivered),
        in_transit_count=in_transit,
        delayed_count=delayed,
        on_time_rate_pct=rate,
        total_freight_usd=freight,
    )
