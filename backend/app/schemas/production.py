"""Production planning, scheduling, products, and batch schemas."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.schemas.common import ORMBaseModel


class ProductCreate(BaseModel):
    sku: str = Field(min_length=2, max_length=48)
    name: str = Field(min_length=2, max_length=160)
    category: str
    unit: str = "units"
    standard_cycle_time_min: float = Field(default=2.5, gt=0)
    unit_price: float = Field(default=120.0, ge=0)
    unit_cost: float = Field(default=65.0, ge=0)
    stock_quantity: int = Field(default=0, ge=0)
    reorder_level: int = Field(default=100, ge=0)
    description: Optional[str] = None


class ProductUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    unit_price: Optional[float] = Field(default=None, ge=0)
    unit_cost: Optional[float] = Field(default=None, ge=0)
    stock_quantity: Optional[int] = Field(default=None, ge=0)
    reorder_level: Optional[int] = Field(default=None, ge=0)
    description: Optional[str] = None


class ProductOut(ORMBaseModel):
    id: int
    sku: str
    name: str
    category: str
    unit: str
    standard_cycle_time_min: float
    unit_price: float
    unit_cost: float
    stock_quantity: int
    reorder_level: int
    description: Optional[str] = None
    created_at: datetime


class ProductionOrderCreate(BaseModel):
    order_number: Optional[str] = None
    product_id: int
    factory_id: int
    target_quantity: int = Field(gt=0)
    priority: str = Field(default="normal", pattern="^(low|normal|high|urgent)$")
    planned_start: datetime
    due_date: datetime
    notes: Optional[str] = None


class ProductionOrderUpdate(BaseModel):
    target_quantity: Optional[int] = Field(default=None, gt=0)
    completed_quantity: Optional[int] = Field(default=None, ge=0)
    scrap_quantity: Optional[int] = Field(default=None, ge=0)
    priority: Optional[str] = Field(default=None, pattern="^(low|normal|high|urgent)$")
    status: Optional[str] = Field(default=None, pattern="^(planned|scheduled|in_progress|completed|on_hold|cancelled)$")
    due_date: Optional[datetime] = None
    notes: Optional[str] = None


class ProductionOrderOut(ORMBaseModel):
    id: int
    order_number: str
    product_id: int
    factory_id: int
    target_quantity: int
    completed_quantity: int
    scrap_quantity: int
    priority: str
    status: str
    planned_start: datetime
    due_date: datetime
    actual_start: Optional[datetime] = None
    actual_end: Optional[datetime] = None
    notes: Optional[str] = None
    created_at: datetime
    product_name: Optional[str] = None
    factory_name: Optional[str] = None


class ProductionScheduleCreate(BaseModel):
    production_order_id: int
    machine_id: int
    shift_name: str = Field(default="morning", pattern="^(morning|afternoon|night)$")
    allocated_units: int = Field(gt=0)
    scheduled_start: datetime
    scheduled_end: datetime


class ProductionScheduleOut(ORMBaseModel):
    id: int
    production_order_id: int
    machine_id: int
    shift_name: str
    allocated_units: int
    scheduled_start: datetime
    scheduled_end: datetime
    status: str
    utilization_impact_pct: float


class ProductionBatchCreate(BaseModel):
    batch_number: Optional[str] = None
    production_order_id: int
    quantity_produced: int = Field(ge=0)
    quantity_rejected: int = Field(default=0, ge=0)
    status: str = Field(default="qc_pending", pattern="^(in_production|qc_pending|approved|quarantined)$")
    manufactured_at: Optional[datetime] = None
    raw_material_lot: Optional[str] = None


class ProductionBatchOut(ORMBaseModel):
    id: int
    batch_number: str
    production_order_id: int
    quantity_produced: int
    quantity_rejected: int
    status: str
    manufactured_at: datetime
    raw_material_lot: Optional[str] = None


class RoutingStepCreate(BaseModel):
    sequence_no: int = Field(ge=1)
    operation_name: str = Field(min_length=2, max_length=120)
    workcenter_type: str = Field(default="CNC", max_length=80)
    setup_minutes: float = Field(default=15.0, ge=0.0)
    run_minutes_per_unit: float = Field(default=2.0, gt=0.0)
    notes: Optional[str] = None


class RoutingStepOut(ORMBaseModel):
    id: int
    product_id: int
    sequence_no: int
    operation_name: str
    workcenter_type: str
    setup_minutes: float
    run_minutes_per_unit: float
    notes: Optional[str] = None
