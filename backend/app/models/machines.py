"""Machine, sensor telemetry, maintenance, and downtime ORM models."""

from datetime import datetime
from typing import List, Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, utcnow


class Machine(Base, TimestampMixin):
    """Industrial equipment registered in a factory department."""

    __tablename__ = "machines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    machine_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    machine_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    manufacturer: Mapped[str] = mapped_column(String(100), nullable=False, default="Siemens Industrial")
    model_number: Mapped[str] = mapped_column(String(80), nullable=False, default="FM-X100")
    serial_number: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    factory_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("factories.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    department_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(
        String(32), default="running", nullable=False, index=True
    )  # running, idle, maintenance, down
    operating_hours: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    utilization_pct: Mapped[float] = mapped_column(Float, default=82.0, nullable=False)
    health_score: Mapped[float] = mapped_column(Float, default=94.0, nullable=False)
    failure_risk_level: Mapped[str] = mapped_column(String(24), default="low", nullable=False, index=True)
    rated_capacity_per_hour: Mapped[int] = mapped_column(Integer, default=120, nullable=False)
    last_maintenance_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    next_maintenance_due: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    factory = relationship("Factory", back_populates="machines")
    department = relationship("Department", back_populates="machines")
    sensor_readings: Mapped[List["MachineSensorReading"]] = relationship(
        "MachineSensorReading", back_populates="machine", cascade="all, delete-orphan"
    )
    maintenance_records: Mapped[List["MaintenanceRecord"]] = relationship(
        "MaintenanceRecord", back_populates="machine", cascade="all, delete-orphan"
    )
    downtime_records: Mapped[List["DowntimeRecord"]] = relationship(
        "DowntimeRecord", back_populates="machine", cascade="all, delete-orphan"
    )
    schedules: Mapped[List["ProductionSchedule"]] = relationship("ProductionSchedule", back_populates="machine")


class MachineSensorReading(Base):
    """Time-series telemetry from machine IoT sensors."""

    __tablename__ = "machine_sensor_readings"
    __table_args__ = (Index("ix_sensor_machine_recorded", "machine_id", "recorded_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    machine_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("machines.id", ondelete="CASCADE"), nullable=False, index=True
    )
    temperature_c: Mapped[float] = mapped_column(Float, nullable=False)
    vibration_mm_s: Mapped[float] = mapped_column(Float, nullable=False)
    pressure_bar: Mapped[float] = mapped_column(Float, nullable=False)
    rpm: Mapped[float] = mapped_column(Float, nullable=False)
    power_kw: Mapped[float] = mapped_column(Float, nullable=False)
    anomaly_flag: Mapped[bool] = mapped_column(default=False, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    machine: Mapped[Machine] = relationship("Machine", back_populates="sensor_readings")


class MaintenanceRecord(Base, TimestampMixin):
    """Preventive, predictive, or corrective machine maintenance ticket."""

    __tablename__ = "maintenance_records"
    __table_args__ = (Index("ix_maint_machine_status", "machine_id", "status"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    machine_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("machines.id", ondelete="CASCADE"), nullable=False, index=True
    )
    maintenance_type: Mapped[str] = mapped_column(
        String(32), nullable=False, index=True
    )  # preventive, predictive, corrective, emergency
    priority: Mapped[str] = mapped_column(String(24), default="medium", nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default="scheduled", nullable=False, index=True
    )  # scheduled, in_progress, completed, cancelled
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    assigned_to: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    scheduled_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cost: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    downtime_hours: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    root_cause: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    machine: Mapped[Machine] = relationship("Machine", back_populates="maintenance_records")


class DowntimeRecord(Base, TimestampMixin):
    """Machine downtime incident log for availability & OEE calculation."""

    __tablename__ = "downtime_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    machine_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("machines.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category: Mapped[str] = mapped_column(
        String(40), nullable=False, index=True
    )  # mechanical, electrical, changeover, material_shortage, planned
    reason: Mapped[str] = mapped_column(String(255), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_minutes: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    production_loss_units: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    machine: Mapped[Machine] = relationship("Machine", back_populates="downtime_records")


class SparePart(Base, TimestampMixin):
    """MRO spare component inventory kept for machine maintenance work orders."""

    __tablename__ = "spare_parts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    part_number: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    compatible_machine_type: Mapped[str] = mapped_column(String(80), nullable=False, default="Universal")
    quantity_on_hand: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reorder_point: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    unit_cost_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)


class SparePartUsage(Base):
    """Spare part consumption ledger tied to a specific maintenance work order."""

    __tablename__ = "spare_part_usages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    maintenance_record_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("maintenance_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    spare_part_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("spare_parts.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    quantity_used: Mapped[int] = mapped_column(Integer, nullable=False)
    total_cost_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class CalibrationRecord(Base, TimestampMixin):
    """Precision calibration certificate and tolerance verification log for a machine."""

    __tablename__ = "calibration_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    machine_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("machines.id", ondelete="CASCADE"), nullable=False, index=True
    )
    standard_reference: Mapped[str] = mapped_column(String(80), nullable=False, default="ISO-9001-CAL")
    calibrated_by: Mapped[str] = mapped_column(String(120), nullable=False)
    calibrated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    due_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    deviation_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
