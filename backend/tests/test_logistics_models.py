"""Unit tests for logistics Shipment & ShipmentEvent ORM models and Pydantic schemas."""

from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from app.models.inventory import Warehouse
from app.models.logistics import Shipment, ShipmentEvent
from app.models.organization import Factory
from app.schemas.logistics import ShipmentCreate, ShipmentOut


def test_shipment_model_persistence_and_cascade(db_session):
    factory = Factory(code="FAC-LOG1", name="Logistics Test Plant", location="Pune", country="India", timezone="UTC")
    db_session.add(factory)
    db_session.flush()

    wh = Warehouse(code="WH-LOG1", name="Main Dispatch Hub", factory_id=factory.id, location="Dock A", capacity_sqm=2500.0)
    db_session.add(wh)
    db_session.flush()

    shipment = Shipment(
        shipment_number="SHP-2026-001",
        direction="outbound",
        warehouse_id=wh.id,
        carrier="BlueDart Freight",
        tracking_code="BD99887766",
        status="in_transit",
        freight_cost_usd=420.5,
        weight_kg=185.0,
        expected_arrival=datetime.now(timezone.utc) + timedelta(days=2),
    )
    shipment.events.append(
        ShipmentEvent(location="Pune Dispatch Gate", event_status="departed", details="Loaded on dock 3")
    )
    db_session.add(shipment)
    db_session.commit()
    db_session.refresh(shipment)

    out = ShipmentOut.model_validate(shipment)
    assert out.shipment_number == "SHP-2026-001"
    assert len(out.events) == 1
    assert out.events[0].location == "Pune Dispatch Gate"


def test_shipment_schema_rejects_negative_cost():
    with pytest.raises(ValidationError):
        ShipmentCreate(
            warehouse_id=1,
            carrier="DHL",
            tracking_code="TRK123",
            freight_cost_usd=-10.0,
            expected_arrival=datetime.now(timezone.utc),
        )
