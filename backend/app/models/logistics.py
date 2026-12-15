"""Supply chain Shipment and ShipmentEvent ORM models."""

from datetime import datetime
from typing import List, Optional

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, utcnow


class Shipment(Base, TimestampMixin):
    """Outbound or inbound logistics shipment / ASN record."""

    __tablename__ = "shipments"
    __table_args__ = (
        Index("ix_shipments_status_eta", "status", "expected_arrival"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    shipment_number: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    direction: Mapped[str] = mapped_column(String(16), default="outbound", nullable=False, index=True)  # outbound, inbound
    customer_order_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("customer_orders.id", ondelete="SET NULL"), nullable=True, index=True
    )
    purchase_order_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("purchase_orders.id", ondelete="SET NULL"), nullable=True, index=True
    )
    warehouse_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("warehouses.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    carrier: Mapped[str] = mapped_column(String(80), nullable=False)
    tracking_code: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    status: Mapped[str] = mapped_column(
        String(24), default="packed", nullable=False, index=True
    )  # packed, in_transit, delayed, delivered, cancelled
    freight_cost_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    weight_kg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    dispatched_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    expected_arrival: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    delivered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    events: Mapped[List["ShipmentEvent"]] = relationship(
        "ShipmentEvent", back_populates="shipment", cascade="all, delete-orphan"
    )


class ShipmentEvent(Base):
    """Checkpoint tracking event along a shipment transit route."""

    __tablename__ = "shipment_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    shipment_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("shipments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    location: Mapped[str] = mapped_column(String(120), nullable=False)
    event_status: Mapped[str] = mapped_column(String(32), nullable=False)
    details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    shipment: Mapped[Shipment] = relationship("Shipment", back_populates="events")
