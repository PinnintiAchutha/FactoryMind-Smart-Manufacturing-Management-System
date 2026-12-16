"""Energy consumption and carbon sustainability telemetry ORM models."""

from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import utcnow


class EnergyMeterReading(Base):
    """Shop-floor power meter reading for sustainability & energy cost tracking."""

    __tablename__ = "energy_meter_readings"
    __table_args__ = (
        Index("ix_energy_factory_recorded", "factory_id", "recorded_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    factory_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("factories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    machine_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("machines.id", ondelete="SET NULL"), nullable=True, index=True
    )
    meter_code: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    kwh_consumed: Mapped[float] = mapped_column(Float, nullable=False)
    peak_kw: Mapped[float] = mapped_column(Float, nullable=False)
    power_factor: Mapped[float] = mapped_column(Float, default=0.95, nullable=False)
    carbon_kg_co2: Mapped[float] = mapped_column(Float, nullable=False)
    tariff_usd_per_kwh: Mapped[float] = mapped_column(Float, default=0.12, nullable=False)
    energy_cost_usd: Mapped[float] = mapped_column(Float, nullable=False)
    shift_label: Mapped[str] = mapped_column(String(24), default="day", nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
