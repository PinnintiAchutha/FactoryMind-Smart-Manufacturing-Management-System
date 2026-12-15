"""Quality management models: QualityInspection, DefectRecord, CorrectiveAction."""

from datetime import datetime
from typing import List, Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, utcnow


class QualityInspection(Base, TimestampMixin):
    """Quality assurance inspection performed on a production batch."""

    __tablename__ = "quality_inspections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    inspection_code: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    batch_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("production_batches.id", ondelete="CASCADE"), nullable=False, index=True
    )
    inspector_name: Mapped[str] = mapped_column(String(120), nullable=False)
    sample_size: Mapped[int] = mapped_column(Integer, nullable=False)
    passed_count: Mapped[int] = mapped_column(Integer, nullable=False)
    rejected_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    quality_score: Mapped[float] = mapped_column(Float, default=100.0, nullable=False)
    result: Mapped[str] = mapped_column(
        String(24), default="passed", nullable=False, index=True
    )  # passed, conditional, failed
    inspected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    batch = relationship("ProductionBatch", back_populates="quality_inspections")
    defects: Mapped[List["DefectRecord"]] = relationship(
        "DefectRecord", back_populates="inspection", cascade="all, delete-orphan"
    )


class DefectRecord(Base, TimestampMixin):
    """Detailed defect classification and root-cause record."""

    __tablename__ = "defect_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    inspection_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("quality_inspections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    defect_type: Mapped[str] = mapped_column(
        String(64), nullable=False, index=True
    )  # dimensional, surface, structural, assembly, electrical
    severity: Mapped[str] = mapped_column(
        String(24), default="minor", nullable=False, index=True
    )  # minor, major, critical
    quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    root_cause: Mapped[str] = mapped_column(Text, nullable=False, default="")
    disposition: Mapped[str] = mapped_column(
        String(32), default="rework", nullable=False
    )  # rework, scrap, return_to_vendor

    inspection: Mapped[QualityInspection] = relationship("QualityInspection", back_populates="defects")
    corrective_actions: Mapped[List["CorrectiveAction"]] = relationship(
        "CorrectiveAction", back_populates="defect", cascade="all, delete-orphan"
    )


class CorrectiveAction(Base, TimestampMixin):
    """CAPA (Corrective and Preventive Action) workflow linked to a defect."""

    __tablename__ = "corrective_actions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    defect_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("defect_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    action_title: Mapped[str] = mapped_column(String(180), nullable=False)
    owner_name: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default="open", nullable=False, index=True
    )  # open, in_progress, verified, closed
    due_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    verification_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    defect: Mapped[DefectRecord] = relationship("DefectRecord", back_populates="corrective_actions")


class QualitySamplingPlan(Base, TimestampMixin):
    """AQL statistical quality sampling plan rules per product category."""

    __tablename__ = "quality_sampling_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    plan_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    product_category: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    inspection_level: Mapped[str] = mapped_column(String(24), default="Level-II", nullable=False)
    aql_limit_pct: Mapped[float] = mapped_column(Float, default=1.5, nullable=False)
    sample_ratio_pct: Mapped[float] = mapped_column(Float, default=5.0, nullable=False)
    min_sample_size: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
