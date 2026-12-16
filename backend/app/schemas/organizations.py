"""Organization and workforce Pydantic schemas."""

from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field

from app.schemas.common import ORMBaseModel


class FactoryCreate(BaseModel):
    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=140)
    location: str = Field(min_length=2, max_length=180)
    country: str = "India"
    timezone: str = "UTC"
    daily_capacity_units: int = Field(default=5000, ge=1)
    is_active: bool = True


class FactoryUpdate(BaseModel):
    name: Optional[str] = None
    location: Optional[str] = None
    country: Optional[str] = None
    timezone: Optional[str] = None
    daily_capacity_units: Optional[int] = Field(default=None, ge=1)
    is_active: Optional[bool] = None


class FactoryOut(ORMBaseModel):
    id: int
    code: str
    name: str
    location: str
    country: str
    timezone: str
    daily_capacity_units: int
    is_active: bool
    created_at: datetime


class DepartmentCreate(BaseModel):
    factory_id: int
    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=120)
    head_name: Optional[str] = None
    target_efficiency_pct: float = Field(default=88.0, ge=1.0, le=100.0)


class DepartmentUpdate(BaseModel):
    name: Optional[str] = None
    head_name: Optional[str] = None
    target_efficiency_pct: Optional[float] = Field(default=None, ge=1.0, le=100.0)


class DepartmentOut(ORMBaseModel):
    id: int
    factory_id: int
    code: str
    name: str
    head_name: Optional[str] = None
    target_efficiency_pct: float
    created_at: datetime


class EmployeeCreate(BaseModel):
    employee_code: str = Field(min_length=2, max_length=32)
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone: Optional[str] = None
    job_title: str
    department_id: int
    skills: List[str] = []
    hourly_rate: float = Field(default=25.0, ge=1.0)
    hire_date: date
    status: str = "active"
    productivity_score: float = Field(default=90.0, ge=0.0, le=100.0)


class EmployeeUpdate(BaseModel):
    full_name: Optional[str] = None
    phone: Optional[str] = None
    job_title: Optional[str] = None
    department_id: Optional[int] = None
    skills: Optional[List[str]] = None
    hourly_rate: Optional[float] = Field(default=None, ge=1.0)
    status: Optional[str] = None
    productivity_score: Optional[float] = Field(default=None, ge=0.0, le=100.0)


class EmployeeOut(ORMBaseModel):
    id: int
    employee_code: str
    full_name: str
    email: str
    phone: Optional[str] = None
    job_title: str
    department_id: int
    skills: List[str] = []
    hourly_rate: float
    hire_date: date
    status: str
    productivity_score: float
    created_at: datetime


class ShiftCreate(BaseModel):
    employee_id: int
    shift_date: date
    shift_name: str = Field(pattern="^(morning|afternoon|night)$")
    start_time: str
    end_time: str
    assigned_line: str = "Line-A"
    notes: Optional[str] = None


class ShiftOut(ORMBaseModel):
    id: int
    employee_id: int
    shift_date: date
    shift_name: str
    start_time: str
    end_time: str
    assigned_line: str
    notes: Optional[str] = None


class AttendanceCreate(BaseModel):
    employee_id: int
    work_date: date
    status: str = Field(default="present", pattern="^(present|absent|leave|late)$")
    hours_worked: float = Field(default=8.0, ge=0.0, le=24.0)
    overtime_hours: float = Field(default=0.0, ge=0.0, le=12.0)
    units_produced: int = Field(default=0, ge=0)


class AttendanceOut(ORMBaseModel):
    id: int
    employee_id: int
    work_date: date
    status: str
    hours_worked: float
    overtime_hours: float
    units_produced: int


class CertificationCreate(BaseModel):
    employee_id: int
    certification_name: str = Field(min_length=2, max_length=120)
    machine_category: str = Field(default="CNC", max_length=80)
    issued_on: date
    expires_on: date


class CertificationOut(ORMBaseModel):
    id: int
    employee_id: int
    certification_name: str
    machine_category: str
    issued_on: date
    expires_on: date
    status: str


class TrainingSessionCreate(BaseModel):
    employee_id: int
    course_title: str = Field(min_length=3, max_length=160)
    instructor: str = Field(min_length=2, max_length=120)
    session_date: date
    duration_hours: float = Field(default=2.0, gt=0.0, le=40.0)
    assessment_score: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    passed: bool = True


class TrainingSessionOut(ORMBaseModel):
    id: int
    employee_id: int
    course_title: str
    instructor: str
    session_date: date
    duration_hours: float
    assessment_score: Optional[float] = None
    passed: bool
