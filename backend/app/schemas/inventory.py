"""Inventory, warehouse, supplier, stock movement, and purchase order schemas."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field

from app.schemas.common import ORMBaseModel


class WarehouseCreate(BaseModel):
    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=120)
    factory_id: int
    location: str
    capacity_sqm: float = Field(default=2500.0, gt=0)


class WarehouseOut(ORMBaseModel):
    id: int
    code: str
    name: str
    factory_id: int
    location: str
    capacity_sqm: float
    is_active: bool


class SupplierCreate(BaseModel):
    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=140)
    contact_person: str
    email: EmailStr
    phone: str
    lead_time_days: int = Field(default=7, ge=1)
    reliability_score: float = Field(default=95.0, ge=0.0, le=100.0)


class SupplierOut(ORMBaseModel):
    id: int
    code: str
    name: str
    contact_person: str
    email: str
    phone: str
    lead_time_days: int
    reliability_score: float
    is_active: bool


class RawMaterialCreate(BaseModel):
    sku: str = Field(min_length=2, max_length=48)
    name: str = Field(min_length=2, max_length=160)
    category: str
    unit: str = "kg"
    unit_cost: float = Field(default=10.0, ge=0)
    reorder_point: float = Field(default=200.0, ge=0)
    safety_stock: float = Field(default=100.0, ge=0)
    supplier_id: Optional[int] = None


class RawMaterialOut(ORMBaseModel):
    id: int
    sku: str
    name: str
    category: str
    unit: str
    unit_cost: float
    reorder_point: float
    safety_stock: float
    supplier_id: Optional[int] = None


class InventoryItemCreate(BaseModel):
    warehouse_id: int
    raw_material_id: int
    quantity_on_hand: float = Field(default=0.0, ge=0.0)
    reserved_quantity: float = Field(default=0.0, ge=0.0)
    bin_location: str = "A-01"


class InventoryItemOut(ORMBaseModel):
    id: int
    warehouse_id: int
    raw_material_id: int
    quantity_on_hand: float
    reserved_quantity: float
    bin_location: str
    material_sku: Optional[str] = None
    material_name: Optional[str] = None
    warehouse_name: Optional[str] = None
    reorder_point: Optional[float] = None
    unit_cost: Optional[float] = None
    is_low_stock: bool = False


class StockMovementCreate(BaseModel):
    inventory_item_id: int
    movement_type: str = Field(pattern="^(inbound|outbound|consumption|adjustment)$")
    quantity: float = Field(gt=0)
    reference_number: Optional[str] = None
    notes: Optional[str] = None


class StockMovementOut(ORMBaseModel):
    id: int
    inventory_item_id: int
    movement_type: str
    quantity: float
    reference_number: Optional[str] = None
    notes: Optional[str] = None
    performed_by: str
    created_at: datetime


class PurchaseOrderItemCreate(BaseModel):
    raw_material_id: int
    quantity: float = Field(gt=0)
    unit_cost: float = Field(ge=0)


class PurchaseOrderCreate(BaseModel):
    po_number: Optional[str] = None
    supplier_id: int
    warehouse_id: int
    expected_delivery: datetime
    notes: Optional[str] = None
    items: List[PurchaseOrderItemCreate] = Field(min_length=1)


class PurchaseOrderItemOut(ORMBaseModel):
    id: int
    raw_material_id: int
    quantity: float
    unit_cost: float


class PurchaseOrderOut(ORMBaseModel):
    id: int
    po_number: str
    supplier_id: int
    warehouse_id: int
    status: str
    total_amount: float
    expected_delivery: datetime
    received_at: Optional[datetime] = None
    notes: Optional[str] = None
    items: List[PurchaseOrderItemOut] = []


class StockTransferCreate(BaseModel):
    source_warehouse_id: int
    destination_warehouse_id: int
    raw_material_id: int
    quantity: float = Field(gt=0.0)
    notes: Optional[str] = None


class StockTransferOut(ORMBaseModel):
    id: int
    transfer_number: str
    source_warehouse_id: int
    destination_warehouse_id: int
    raw_material_id: int
    quantity: float
    status: str
    requested_by: str
    completed_at: Optional[datetime] = None
    notes: Optional[str] = None
    created_at: datetime


class SupplierQuoteCreate(BaseModel):
    quote_code: Optional[str] = None
    supplier_id: int
    raw_material_id: int
    unit_price_usd: float = Field(gt=0.0)
    lead_time_days: int = Field(default=7, ge=1)
    min_order_qty: float = Field(default=1.0, gt=0.0)
    valid_until: datetime
    notes: Optional[str] = None


class SupplierQuoteOut(ORMBaseModel):
    id: int
    quote_code: str
    supplier_id: int
    raw_material_id: int
    unit_price_usd: float
    lead_time_days: int
    min_order_qty: float
    valid_until: datetime
    status: str
    notes: Optional[str] = None
    created_at: datetime
