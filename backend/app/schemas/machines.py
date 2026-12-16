"""Machine, telemetry, maintenance, and downtime schemas."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.schemas.common import ORMBaseModel


class MachineCreate(BaseModel):
    machine_code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=120)
    machine_type: str
    manufacturer: str = "Siemens Industrial"
    model_number: str = "FM-X100"
    serial_number: str
    factory_id: int
    department_id: int
    status: str = Field(default="running", pattern="^(running|idle|maintenance|down)$")
    operating_hours: float = Field(default=0.0, ge=0.0)
    utilization_pct: float = Field(default=82.0, ge=0.0, le=100.0)
    health_score: float = Field(default=95.0, ge=0.0, le=100.0)
    rated_capacity_per_hour: int = Field(default=120, gt=0)


class MachineUpdate(BaseModel):
    name: Optional[str] = None
    status: Optional[str] = Field(default=None, pattern="^(running|idle|maintenance|down)$")
    operating_hours: Optional[float] = Field(default=None, ge=0.0)
    utilization_pct: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    health_score: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    failure_risk_level: Optional[str] = Field(default=None, pattern="^(low|medium|high|critical)$")
    next_maintenance_due: Optional[datetime] = None


class MachineOut(ORMBaseModel):
    id: int
    machine_code: str
    name: str
    machine_type: str
    manufacturer: str
    model_number: str
    serial_number: str
    factory_id: int
    department_id: int
    status: str
    operating_hours: float
    utilization_pct: float
    health_score: float
    failure_risk_level: str
    rated_capacity_per_hour: int
    last_maintenance_at: Optional[datetime] = None
    next_maintenance_due: Optional[datetime] = None
    created_at: datetime


class SensorReadingCreate(BaseModel):
    machine_id: int
    temperature_c: float
    vibration_mm_s: float = Field(ge=0.0)
    pressure_bar: float = Field(ge=0.0)
    rpm: float = Field(ge=0.0)
    power_kw: float = Field(ge=0.0)


class SensorReadingOut(ORMBaseModel):
    id: int
    machine_id: int
    temperature_c: float
    vibration_mm_s: float
    pressure_bar: float
    rpm: float
    power_kw: float
    anomaly_flag: bool
    recorded_at: datetime


class MaintenanceCreate(BaseModel):
    machine_id: int
    maintenance_type: str = Field(pattern="^(preventive|predictive|corrective|emergency)$")
    priority: str = Field(default="medium", pattern="^(low|medium|high|critical)$")
    title: str = Field(min_length=3, max_length=180)
    description: str = ""
    assigned_to: Optional[str] = None
    scheduled_date: datetime
    cost: float = Field(default=0.0, ge=0.0)


class MaintenanceUpdate(BaseModel):
    status: Optional[str] = Field(default=None, pattern="^(scheduled|in_progress|completed|cancelled)$")
    priority: Optional[str] = Field(default=None, pattern="^(low|medium|high|critical)$")
    assigned_to: Optional[str] = None
    cost: Optional[float] = Field(default=None, ge=0.0)
    downtime_hours: Optional[float] = Field(default=None, ge=0.0)
    root_cause: Optional[str] = None


class MaintenanceOut(ORMBaseModel):
    id: int
    machine_id: int
    maintenance_type: str
    priority: str
    status: str
    title: str
    description: str
    assigned_to: Optional[str] = None
    scheduled_date: datetime
    completed_at: Optional[datetime] = None
    cost: float
    downtime_hours: float
    root_cause: Optional[str] = None
    created_at: datetime


class DowntimeCreate(BaseModel):
    machine_id: int
    category: str = Field(pattern="^(mechanical|electrical|changeover|material_shortage|planned)$")
    reason: str
    started_at: datetime
    ended_at: Optional[datetime] = None
    duration_minutes: float = Field(default=30.0, ge=0.0)
    production_loss_units: int = Field(default=0, ge=0)


class DowntimeOut(ORMBaseModel):
    id: int
    machine_id: int
    category: str
    reason: str
    started_at: datetime
    ended_at: Optional[datetime] = None
    duration_minutes: float
    production_loss_units: int


class SparePartCreate(BaseModel):
    part_number: str = Field(min_length=2, max_length=48)
    name: str = Field(min_length=2, max_length=160)
    compatible_machine_type: str = "Universal"
    quantity_on_hand: int = Field(default=0, ge=0)
    reorder_point: int = Field(default=5, ge=0)
    unit_cost_usd: float = Field(default=0.0, ge=0.0)


class SparePartOut(ORMBaseModel):
    id: int
    part_number: str
    name: str
    compatible_machine_type: str
    quantity_on_hand: int
    reorder_point: int
    unit_cost_usd: float
    created_at: datetime


class SparePartUsageCreate(BaseModel):
    spare_part_id: int
    quantity_used: int = Field(gt=0)


class SparePartUsageOut(ORMBaseModel):
    id: int
    maintenance_record_id: int
    spare_part_id: int
    quantity_used: int
    total_cost_usd: float
    recorded_at: datetime


class CalibrationCreate(BaseModel):
    standard_reference: str = Field(default="ISO-9001-CAL", max_length=80)
    calibrated_by: str = Field(min_length=2, max_length=120)
    due_date: datetime
    deviation_pct: float = Field(default=0.0, ge=0.0, le=100.0)
    passed: bool = True
    notes: Optional[str] = None


class CalibrationOut(ORMBaseModel):
    id: int
    machine_id: int
    standard_reference: str
    calibrated_by: str
    calibrated_at: datetime
    due_date: datetime
    deviation_pct: float
    passed: bool
    notes: Optional[str] = None
