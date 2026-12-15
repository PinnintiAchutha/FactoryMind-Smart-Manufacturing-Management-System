"""Customer and CustomerOrder ORM models."""

from datetime import datetime
from typing import List, Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin


class Customer(Base, TimestampMixin):
    """Enterprise customer placing manufacturing sales orders."""

    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    customer_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    industry: Mapped[str] = mapped_column(String(80), nullable=False, default="Automotive")
    contact_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(160), nullable=False)
    phone: Mapped[str] = mapped_column(String(40), nullable=False)
    address: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    tier: Mapped[str] = mapped_column(String(24), default="standard", nullable=False)  # strategic, enterprise, standard
    credit_limit_usd: Mapped[float] = mapped_column(Float, default=100000.0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    orders: Mapped[List["CustomerOrder"]] = relationship("CustomerOrder", back_populates="customer")


class CustomerOrder(Base, TimestampMixin):
    """Customer fulfillment order with delivery tracking and priority."""

    __tablename__ = "customer_orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    order_number: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    customer_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    priority: Mapped[str] = mapped_column(
        String(24), default="normal", nullable=False, index=True
    )  # low, normal, high, urgent
    status: Mapped[str] = mapped_column(
        String(32), default="pending", nullable=False, index=True
    )  # pending, confirmed, in_production, shipped, delivered, cancelled
    total_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    order_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    delivery_due_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    delivered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    customer: Mapped[Customer] = relationship("Customer", back_populates="orders")
    items: Mapped[List["CustomerOrderItem"]] = relationship(
        "CustomerOrderItem", back_populates="customer_order", cascade="all, delete-orphan"
    )


class CustomerOrderItem(Base):
    """Line item inside a customer order."""

    __tablename__ = "customer_order_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    customer_order_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("customer_orders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("products.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[float] = mapped_column(Float, nullable=False)

    customer_order: Mapped[CustomerOrder] = relationship("CustomerOrder", back_populates="items")
    product = relationship("Product", back_populates="customer_order_items")
