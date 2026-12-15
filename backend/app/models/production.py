"""Production planning, scheduling, products, and batch ORM models."""

from datetime import datetime
from typing import List, Optional

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin


class Product(Base, TimestampMixin):
    """Manufactured finished good SKU."""

    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    sku: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    unit: Mapped[str] = mapped_column(String(24), default="units", nullable=False)
    standard_cycle_time_min: Mapped[float] = mapped_column(Float, default=2.5, nullable=False)
    unit_price: Mapped[float] = mapped_column(Float, default=120.0, nullable=False)
    unit_cost: Mapped[float] = mapped_column(Float, default=65.0, nullable=False)
    stock_quantity: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reorder_level: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    production_orders: Mapped[List["ProductionOrder"]] = relationship("ProductionOrder", back_populates="product")
    customer_order_items: Mapped[List["CustomerOrderItem"]] = relationship(
        "CustomerOrderItem", back_populates="product"
    )


class ProductionOrder(Base, TimestampMixin):
    """Top-level manufacturing order with target quantities and timeline."""

    __tablename__ = "production_orders"
    __table_args__ = (Index("ix_prod_order_status_due", "status", "due_date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    order_number: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    product_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("products.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    factory_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("factories.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    target_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    completed_quantity: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    scrap_quantity: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    priority: Mapped[str] = mapped_column(String(24), default="normal", nullable=False, index=True)
    status: Mapped[str] = mapped_column(
        String(32), default="planned", nullable=False, index=True
    )  # planned, scheduled, in_progress, completed, on_hold, cancelled
    planned_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    due_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    actual_start: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    actual_end: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    product: Mapped[Product] = relationship("Product", back_populates="production_orders")
    factory = relationship("Factory", back_populates="production_orders")
    schedules: Mapped[List["ProductionSchedule"]] = relationship(
        "ProductionSchedule", back_populates="production_order", cascade="all, delete-orphan"
    )
    batches: Mapped[List["ProductionBatch"]] = relationship(
        "ProductionBatch", back_populates="production_order", cascade="all, delete-orphan"
    )


class ProductionSchedule(Base, TimestampMixin):
    """Machine & shift allocation for a production order."""

    __tablename__ = "production_schedules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    production_order_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("production_orders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    machine_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("machines.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    shift_name: Mapped[str] = mapped_column(String(32), default="morning", nullable=False)
    allocated_units: Mapped[int] = mapped_column(Integer, nullable=False)
    scheduled_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    scheduled_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="scheduled", nullable=False)
    utilization_impact_pct: Mapped[float] = mapped_column(Float, default=20.0, nullable=False)

    production_order: Mapped[ProductionOrder] = relationship("ProductionOrder", back_populates="schedules")
    machine = relationship("Machine", back_populates="schedules")


class ProductionBatch(Base, TimestampMixin):
    """Traceable manufacturing batch produced under a production order."""

    __tablename__ = "production_batches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    batch_number: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    production_order_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("production_orders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    quantity_produced: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    quantity_rejected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default="in_production", nullable=False, index=True
    )  # in_production, qc_pending, approved, quarantined
    manufactured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    raw_material_lot: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    production_order: Mapped[ProductionOrder] = relationship("ProductionOrder", back_populates="batches")
    quality_inspections: Mapped[List["QualityInspection"]] = relationship(
        "QualityInspection", back_populates="batch"
    )


class RoutingStep(Base, TimestampMixin):
    """Sequential manufacturing operation routing step defined per product."""

    __tablename__ = "routing_steps"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    product_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sequence_no: Mapped[int] = mapped_column(Integer, nullable=False)
    operation_name: Mapped[str] = mapped_column(String(120), nullable=False)
    workcenter_type: Mapped[str] = mapped_column(String(80), nullable=False, default="CNC")
    setup_minutes: Mapped[float] = mapped_column(Float, default=15.0, nullable=False)
    run_minutes_per_unit: Mapped[float] = mapped_column(Float, default=2.0, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

