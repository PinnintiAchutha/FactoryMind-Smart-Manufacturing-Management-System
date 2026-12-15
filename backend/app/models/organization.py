"""Organization models: Factory, Department, Employee, ShiftSchedule, AttendanceRecord."""

from datetime import date, datetime
from typing import List, Optional

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin


class Factory(Base, TimestampMixin):
    """Physical manufacturing plant supporting multi-factory operations."""

    __tablename__ = "factories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    location: Mapped[str] = mapped_column(String(180), nullable=False)
    country: Mapped[str] = mapped_column(String(80), nullable=False, default="India")
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="UTC")
    daily_capacity_units: Mapped[int] = mapped_column(Integer, nullable=False, default=5000)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    departments: Mapped[List["Department"]] = relationship(
        "Department", back_populates="factory", cascade="all, delete-orphan"
    )
    machines: Mapped[List["Machine"]] = relationship("Machine", back_populates="factory")
    warehouses: Mapped[List["Warehouse"]] = relationship("Warehouse", back_populates="factory")
    production_orders: Mapped[List["ProductionOrder"]] = relationship("ProductionOrder", back_populates="factory")
    users: Mapped[List["User"]] = relationship("User", back_populates="factory")


class Department(Base, TimestampMixin):
    """Manufacturing department within a factory."""

    __tablename__ = "departments"
    __table_args__ = (Index("ix_department_factory_code", "factory_id", "code", unique=True),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    factory_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("factories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    head_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    target_efficiency_pct: Mapped[float] = mapped_column(Float, default=88.0, nullable=False)

    factory: Mapped[Factory] = relationship("Factory", back_populates="departments")
    employees: Mapped[List["Employee"]] = relationship("Employee", back_populates="department")
    machines: Mapped[List["Machine"]] = relationship("Machine", back_populates="department")


class Employee(Base, TimestampMixin):
    """Workforce member assigned to a department and factory."""

    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(160), unique=True, nullable=False, index=True)
    phone: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    job_title: Mapped[str] = mapped_column(String(100), nullable=False)
    department_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, unique=True
    )
    skills: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    hourly_rate: Mapped[float] = mapped_column(Float, default=25.0, nullable=False)
    hire_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False, index=True)
    productivity_score: Mapped[float] = mapped_column(Float, default=90.0, nullable=False)

    department: Mapped[Department] = relationship("Department", back_populates="employees")
    shifts: Mapped[List["ShiftSchedule"]] = relationship(
        "ShiftSchedule", back_populates="employee", cascade="all, delete-orphan"
    )
    attendance_records: Mapped[List["AttendanceRecord"]] = relationship(
        "AttendanceRecord", back_populates="employee", cascade="all, delete-orphan"
    )


class ShiftSchedule(Base, TimestampMixin):
    """Workforce shift allocation."""

    __tablename__ = "shift_schedules"
    __table_args__ = (Index("ix_shift_employee_date", "employee_id", "shift_date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    shift_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    shift_name: Mapped[str] = mapped_column(String(32), nullable=False)  # morning, afternoon, night
    start_time: Mapped[str] = mapped_column(String(16), nullable=False)
    end_time: Mapped[str] = mapped_column(String(16), nullable=False)
    assigned_line: Mapped[str] = mapped_column(String(80), nullable=False, default="Line-A")
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    employee: Mapped[Employee] = relationship("Employee", back_populates="shifts")


class AttendanceRecord(Base, TimestampMixin):
    """Daily employee attendance and overtime log."""

    __tablename__ = "attendance_records"
    __table_args__ = (Index("ix_attendance_emp_date", "employee_id", "work_date", unique=True),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    work_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="present")  # present, absent, leave, late
    hours_worked: Mapped[float] = mapped_column(Float, nullable=False, default=8.0)
    overtime_hours: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    units_produced: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    check_in_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    check_out_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    employee: Mapped[Employee] = relationship("Employee", back_populates="attendance_records")


class OperatorCertification(Base, TimestampMixin):
    """Safety and machine-operation qualification record for an employee."""

    __tablename__ = "operator_certifications"
    __table_args__ = (Index("ix_cert_emp_expiry", "employee_id", "expires_on"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    certification_name: Mapped[str] = mapped_column(String(120), nullable=False)
    machine_category: Mapped[str] = mapped_column(String(80), nullable=False, default="CNC")
    issued_on: Mapped[date] = mapped_column(Date, nullable=False)
    expires_on: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(24), default="active", nullable=False)


class TrainingSession(Base, TimestampMixin):
    """Completed or scheduled workforce upskilling and safety training session."""

    __tablename__ = "training_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    course_title: Mapped[str] = mapped_column(String(160), nullable=False)
    instructor: Mapped[str] = mapped_column(String(120), nullable=False)
    session_date: Mapped[date] = mapped_column(Date, nullable=False)
    duration_hours: Mapped[float] = mapped_column(Float, default=2.0, nullable=False)
    assessment_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    passed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

