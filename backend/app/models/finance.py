"""Financial Management, Cost Centers, Budgets, and Manufacturing Cost Ledger models."""

from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, utcnow


class CostCenter(Base, TimestampMixin):
    """Plant or department cost center with allocated budget."""

    __tablename__ = "cost_centers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    factory_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("factories.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    department_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("departments.id", ondelete="SET NULL"), nullable=True, index=True
    )
    monthly_budget_usd: Mapped[float] = mapped_column(Float, default=50000.0, nullable=False)
    manager_name: Mapped[str] = mapped_column(String(120), default="Plant Controller", nullable=False)

    factory = relationship("Factory")
    department = relationship("Department")


class ManufacturingCostEntry(Base):
    """Immutable manufacturing cost ledger entry (material, labor, energy, maintenance, scrap)."""

    __tablename__ = "manufacturing_cost_entries"
    __table_args__ = (Index("ix_cost_entry_cat_date", "category", "recorded_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    cost_center_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("cost_centers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    production_order_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("production_orders.id", ondelete="SET NULL"), nullable=True, index=True
    )
    category: Mapped[str] = mapped_column(
        String(32), nullable=False, index=True
    )  # material, labor, energy, maintenance, overhead, scrap
    amount_usd: Mapped[float] = mapped_column(Float, nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    reference_code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    recorded_by: Mapped[str] = mapped_column(String(64), default="system", nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    cost_center: Mapped[CostCenter] = relationship("CostCenter")


class ProductionBudget(Base, TimestampMixin):
    """Periodic manufacturing budget allocation and variance tracking."""

    __tablename__ = "production_budgets"
    __table_args__ = (Index("ix_budget_period_cc", "fiscal_period", "cost_center_id", "category", unique=True),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    fiscal_period: Mapped[str] = mapped_column(String(16), nullable=False, index=True)  # e.g. 2026-12
    cost_center_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("cost_centers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    allocated_usd: Mapped[float] = mapped_column(Float, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    cost_center: Mapped[CostCenter] = relationship("CostCenter")


class CustomerInvoice(Base, TimestampMixin):
    """Accounts receivable invoice issued for a customer order."""

    __tablename__ = "customer_invoices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    invoice_number: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    customer_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    customer_order_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("customer_orders.id", ondelete="SET NULL"), nullable=True, index=True
    )
    amount_usd: Mapped[float] = mapped_column(Float, nullable=False)
    paid_amount_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    due_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    paid_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="open", nullable=False, index=True)  # open, partial, paid
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
