"""Pydantic schemas for Financial Management & Manufacturing Cost Accounting."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.schemas.common import ORMBaseModel


class CostCenterCreate(BaseModel):
    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=120)
    factory_id: int
    department_id: Optional[int] = None
    monthly_budget_usd: float = Field(default=50000.0, gt=0)
    manager_name: str = "Plant Controller"


class CostCenterOut(ORMBaseModel):
    id: int
    code: str
    name: str
    factory_id: int
    department_id: Optional[int] = None
    monthly_budget_usd: float
    manager_name: str
    created_at: datetime


class CostEntryCreate(BaseModel):
    cost_center_id: int
    production_order_id: Optional[int] = None
    category: str = Field(pattern="^(material|labor|energy|maintenance|overhead|scrap)$")
    amount_usd: float = Field(gt=0)
    description: str = Field(min_length=3, max_length=255)
    reference_code: Optional[str] = None


class CostEntryOut(ORMBaseModel):
    id: int
    cost_center_id: int
    production_order_id: Optional[int] = None
    category: str
    amount_usd: float
    description: str
    reference_code: Optional[str] = None
    recorded_by: str
    recorded_at: datetime


class BudgetCreate(BaseModel):
    fiscal_period: str = Field(min_length=4, max_length=16)
    cost_center_id: int
    category: str = Field(pattern="^(material|labor|energy|maintenance|overhead|scrap)$")
    allocated_usd: float = Field(gt=0)
    notes: Optional[str] = None


class BudgetOut(ORMBaseModel):
    id: int
    fiscal_period: str
    cost_center_id: int
    category: str
    allocated_usd: float
    notes: Optional[str] = None
    created_at: datetime


class InvoiceCreate(BaseModel):
    customer_id: int
    customer_order_id: Optional[int] = None
    amount_usd: float = Field(gt=0.0)
    due_date: datetime
    notes: Optional[str] = None


class InvoicePaymentCreate(BaseModel):
    payment_usd: float = Field(gt=0.0)


class InvoiceOut(ORMBaseModel):
    id: int
    invoice_number: str
    customer_id: int
    customer_order_id: Optional[int] = None
    amount_usd: float
    paid_amount_usd: float
    issued_at: datetime
    due_date: datetime
    paid_at: Optional[datetime] = None
    status: str
    notes: Optional[str] = None
    created_at: datetime
