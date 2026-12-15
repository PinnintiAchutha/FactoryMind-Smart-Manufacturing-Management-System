"""Inventory, Warehouse, RawMaterial, Supplier, StockMovement, and PurchaseOrder ORM models."""

from datetime import datetime
from typing import List, Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, utcnow


class Warehouse(Base, TimestampMixin):
    """Storage facility supporting multi-warehouse inventory."""

    __tablename__ = "warehouses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    factory_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("factories.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    location: Mapped[str] = mapped_column(String(160), nullable=False)
    capacity_sqm: Mapped[float] = mapped_column(Float, default=2500.0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    factory = relationship("Factory", back_populates="warehouses")
    inventory_items: Mapped[List["InventoryItem"]] = relationship(
        "InventoryItem", back_populates="warehouse", cascade="all, delete-orphan"
    )


class Supplier(Base, TimestampMixin):
    """Raw material supplier and vendor performance rating."""

    __tablename__ = "suppliers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    contact_person: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(160), nullable=False)
    phone: Mapped[str] = mapped_column(String(40), nullable=False)
    lead_time_days: Mapped[int] = mapped_column(Integer, default=7, nullable=False)
    reliability_score: Mapped[float] = mapped_column(Float, default=95.0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    raw_materials: Mapped[List["RawMaterial"]] = relationship("RawMaterial", back_populates="supplier")
    purchase_orders: Mapped[List["PurchaseOrder"]] = relationship("PurchaseOrder", back_populates="supplier")


class RawMaterial(Base, TimestampMixin):
    """Raw material SKU consumed in manufacturing."""

    __tablename__ = "raw_materials"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    sku: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    unit: Mapped[str] = mapped_column(String(24), default="kg", nullable=False)
    unit_cost: Mapped[float] = mapped_column(Float, default=10.0, nullable=False)
    reorder_point: Mapped[float] = mapped_column(Float, default=200.0, nullable=False)
    safety_stock: Mapped[float] = mapped_column(Float, default=100.0, nullable=False)
    supplier_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("suppliers.id", ondelete="SET NULL"), nullable=True, index=True
    )

    supplier: Mapped[Optional[Supplier]] = relationship("Supplier", back_populates="raw_materials")
    inventory_items: Mapped[List["InventoryItem"]] = relationship(
        "InventoryItem", back_populates="raw_material", cascade="all, delete-orphan"
    )
    purchase_order_items: Mapped[List["PurchaseOrderItem"]] = relationship(
        "PurchaseOrderItem", back_populates="raw_material"
    )


class InventoryItem(Base, TimestampMixin):
    """Current stock level of a raw material inside a specific warehouse."""

    __tablename__ = "inventory_items"
    __table_args__ = (Index("ix_inv_wh_mat", "warehouse_id", "raw_material_id", unique=True),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    warehouse_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    raw_material_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("raw_materials.id", ondelete="CASCADE"), nullable=False, index=True
    )
    quantity_on_hand: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    reserved_quantity: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    bin_location: Mapped[str] = mapped_column(String(48), default="A-01", nullable=False)
    last_counted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    warehouse: Mapped[Warehouse] = relationship("Warehouse", back_populates="inventory_items")
    raw_material: Mapped[RawMaterial] = relationship("RawMaterial", back_populates="inventory_items")
    movements: Mapped[List["StockMovement"]] = relationship(
        "StockMovement", back_populates="inventory_item", cascade="all, delete-orphan"
    )


class StockMovement(Base):
    """Immutable ledger of inventory receipts, consumptions, and adjustments."""

    __tablename__ = "stock_movements"
    __table_args__ = (Index("ix_stock_mov_item_date", "inventory_item_id", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    inventory_item_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("inventory_items.id", ondelete="CASCADE"), nullable=False, index=True
    )
    movement_type: Mapped[str] = mapped_column(
        String(32), nullable=False, index=True
    )  # inbound, outbound, consumption, adjustment
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    reference_number: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    performed_by: Mapped[str] = mapped_column(String(80), default="system", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    inventory_item: Mapped[InventoryItem] = relationship("InventoryItem", back_populates="movements")


class PurchaseOrder(Base, TimestampMixin):
    """Procurement order placed with a raw material supplier."""

    __tablename__ = "purchase_orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    po_number: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    supplier_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("suppliers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    warehouse_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("warehouses.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(
        String(32), default="draft", nullable=False, index=True
    )  # draft, ordered, received, cancelled
    total_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    expected_delivery: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    received_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    supplier: Mapped[Supplier] = relationship("Supplier", back_populates="purchase_orders")
    warehouse: Mapped[Warehouse] = relationship("Warehouse")
    items: Mapped[List["PurchaseOrderItem"]] = relationship(
        "PurchaseOrderItem", back_populates="purchase_order", cascade="all, delete-orphan"
    )


class PurchaseOrderItem(Base):
    """Line item inside a procurement purchase order."""

    __tablename__ = "purchase_order_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    purchase_order_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("purchase_orders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    raw_material_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("raw_materials.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    unit_cost: Mapped[float] = mapped_column(Float, nullable=False)

    purchase_order: Mapped[PurchaseOrder] = relationship("PurchaseOrder", back_populates="items")
    raw_material: Mapped[RawMaterial] = relationship("RawMaterial", back_populates="purchase_order_items")


class StockTransfer(Base, TimestampMixin):
    """Inter-warehouse or inter-factory raw material stock transfer request."""

    __tablename__ = "stock_transfers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    transfer_number: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    source_warehouse_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("warehouses.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    destination_warehouse_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("warehouses.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    raw_material_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("raw_materials.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False, index=True)
    requested_by: Mapped[str] = mapped_column(String(80), default="system", nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class SupplierQuote(Base, TimestampMixin):
    """Supplier Request-for-Quote (RFQ) pricing and lead-time bid."""

    __tablename__ = "supplier_quotes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    quote_code: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    supplier_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("suppliers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    raw_material_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("raw_materials.id", ondelete="CASCADE"), nullable=False, index=True
    )
    unit_price_usd: Mapped[float] = mapped_column(Float, nullable=False)
    lead_time_days: Mapped[int] = mapped_column(Integer, default=7, nullable=False)
    min_order_qty: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    valid_until: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="active", nullable=False, index=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    supplier: Mapped[Supplier] = relationship("Supplier")
    raw_material: Mapped[RawMaterial] = relationship("RawMaterial")

