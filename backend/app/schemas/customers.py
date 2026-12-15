"""Customer, CustomerOrder, Notification, and ML schemas."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, EmailStr, Field

from app.schemas.common import ORMBaseModel


class CustomerCreate(BaseModel):
    customer_code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=160)
    industry: str = "Automotive"
    contact_name: str
    email: EmailStr
    phone: str
    address: str = ""
    tier: str = Field(default="standard", pattern="^(strategic|enterprise|standard)$")
    credit_limit_usd: float = Field(default=100000.0, ge=0.0)


class CustomerUpdate(BaseModel):
    contact_name: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    tier: Optional[str] = Field(default=None, pattern="^(strategic|enterprise|standard)$")
    credit_limit_usd: Optional[float] = Field(default=None, ge=0.0)
    is_active: Optional[bool] = None


class CustomerOut(ORMBaseModel):
    id: int
    customer_code: str
    name: str
    industry: str
    contact_name: str
    email: str
    phone: str
    address: str
    tier: str
    credit_limit_usd: float
    is_active: bool


class CustomerOrderItemCreate(BaseModel):
    product_id: int
    quantity: int = Field(gt=0)
    unit_price: Optional[float] = Field(default=None, ge=0)


class CustomerOrderCreate(BaseModel):
    order_number: Optional[str] = None
    customer_id: int
    priority: str = Field(default="normal", pattern="^(low|normal|high|urgent)$")
    delivery_due_date: datetime
    notes: Optional[str] = None
    items: List[CustomerOrderItemCreate] = Field(min_length=1)


class CustomerOrderUpdate(BaseModel):
    priority: Optional[str] = Field(default=None, pattern="^(low|normal|high|urgent)$")
    status: Optional[str] = Field(default=None, pattern="^(pending|confirmed|in_production|shipped|delivered|cancelled)$")
    delivery_due_date: Optional[datetime] = None
    notes: Optional[str] = None


class CustomerOrderItemOut(ORMBaseModel):
    id: int
    product_id: int
    quantity: int
    unit_price: float


class CustomerOrderOut(ORMBaseModel):
    id: int
    order_number: str
    customer_id: int
    priority: str
    status: str
    total_amount: float
    order_date: datetime
    delivery_due_date: datetime
    delivered_at: Optional[datetime] = None
    notes: Optional[str] = None
    items: List[CustomerOrderItemOut] = []


class NotificationOut(ORMBaseModel):
    id: int
    user_id: Optional[int] = None
    category: str
    severity: str
    title: str
    message: str
    entity_type: Optional[str] = None
    entity_id: Optional[str] = None
    is_read: bool
    created_at: datetime


class NotificationPreferenceUpdate(BaseModel):
    low_inventory_enabled: Optional[bool] = None
    maintenance_enabled: Optional[bool] = None
    production_delay_enabled: Optional[bool] = None
    quality_failure_enabled: Optional[bool] = None
    order_deadline_enabled: Optional[bool] = None
    realtime_ws_enabled: Optional[bool] = None


class NotificationPreferenceOut(ORMBaseModel):
    user_id: int
    low_inventory_enabled: bool
    maintenance_enabled: bool
    production_delay_enabled: bool
    quality_failure_enabled: bool
    order_deadline_enabled: bool
    realtime_ws_enabled: bool


class MLModelRecordOut(ORMBaseModel):
    id: int
    model_key: str
    display_name: str
    algorithm: str
    task_type: str
    version: str
    training_rows: int
    validation_metrics: Dict[str, Any]
    feature_names: List[str]
    trained_at: datetime
    is_active: bool


class MachineFailurePredictRequest(BaseModel):
    machine_id: Optional[int] = None
    temperature_c: float = 72.0
    vibration_mm_s: float = 3.2
    pressure_bar: float = 6.5
    rpm: float = 1450.0
    power_kw: float = 18.5
    operating_hours: float = 2400.0
    days_since_maintenance: float = 25.0


class DemandForecastRequest(BaseModel):
    month: int = Field(ge=1, le=12, default=6)
    day_of_week: int = Field(ge=0, le=6, default=2)
    promo_active: int = Field(ge=0, le=1, default=0)
    unit_price: float = Field(gt=0, default=120.0)
    lag_7d_units: float = Field(ge=0, default=420.0)
    lag_30d_avg_units: float = Field(ge=0, default=400.0)
    backlog_units: float = Field(ge=0, default=180.0)


class InventoryForecastRequest(BaseModel):
    current_stock: float = Field(ge=0, default=450.0)
    daily_production_rate: float = Field(ge=0, default=320.0)
    material_per_unit: float = Field(gt=0, default=1.4)
    lead_time_days: int = Field(ge=1, default=7)
    safety_stock: float = Field(ge=0, default=120.0)
    supplier_reliability: float = Field(ge=0, le=100, default=94.0)


class DefectClassifyRequest(BaseModel):
    temperature_c: float = 74.0
    vibration_mm_s: float = 3.8
    cycle_time_sec: float = 145.0
    material_thickness_mm: float = 4.2
    operator_experience_yrs: float = 4.5
    line_speed_pct: float = 88.0


class EfficiencyPredictRequest(BaseModel):
    planned_runtime_min: float = Field(gt=0, default=480.0)
    downtime_min: float = Field(ge=0, default=28.0)
    ideal_cycle_sec: float = Field(gt=0, default=45.0)
    units_produced: int = Field(ge=0, default=540)
    defective_units: int = Field(ge=0, default=9)
    shift_workers: int = Field(ge=1, default=12)
    machine_health_score: float = Field(ge=0, le=100, default=91.0)


class AnomalyDetectRequest(BaseModel):
    machine_id: Optional[int] = None
    temperature_c: float = 71.0
    vibration_mm_s: float = 2.6
    pressure_bar: float = 6.2
    rpm: float = 1500.0
    power_kw: float = 17.5
