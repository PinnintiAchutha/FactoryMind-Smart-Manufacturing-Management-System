"""Pydantic schemas for logistics shipments and ASN tracking events."""

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class ShipmentEventCreate(BaseModel):
    location: str = Field(min_length=2, max_length=120)
    event_status: str = Field(min_length=2, max_length=32)
    details: Optional[str] = None


class ShipmentEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    shipment_id: int
    location: str
    event_status: str
    details: Optional[str]
    occurred_at: datetime


class ShipmentCreate(BaseModel):
    direction: Literal["outbound", "inbound"] = "outbound"
    customer_order_id: Optional[int] = None
    purchase_order_id: Optional[int] = None
    warehouse_id: int
    carrier: str = Field(min_length=2, max_length=80)
    tracking_code: str = Field(min_length=3, max_length=80)
    freight_cost_usd: float = Field(default=0.0, ge=0.0)
    weight_kg: float = Field(default=0.0, ge=0.0)
    expected_arrival: datetime
    notes: Optional[str] = None


class ShipmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    shipment_number: str
    direction: str
    customer_order_id: Optional[int]
    purchase_order_id: Optional[int]
    warehouse_id: int
    carrier: str
    tracking_code: str
    status: str
    freight_cost_usd: float
    weight_kg: float
    dispatched_at: Optional[datetime]
    expected_arrival: datetime
    delivered_at: Optional[datetime]
    notes: Optional[str]
    created_at: datetime
    events: List[ShipmentEventOut] = []


class ShipmentOnTimeAnalytics(BaseModel):
    total_shipments: int
    delivered_count: int
    in_transit_count: int
    delayed_count: int
    on_time_rate_pct: float
    total_freight_usd: float
