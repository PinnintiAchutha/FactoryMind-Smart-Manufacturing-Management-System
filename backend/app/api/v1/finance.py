"""Financial Management, Cost Centers, Manufacturing Cost Ledger, and Profitability APIs."""

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, require_permissions
from app.models.auth import User
from app.models.customers import Customer, CustomerOrder
from app.models.finance import CostCenter, CustomerInvoice, ManufacturingCostEntry, ProductionBudget
from app.models.organization import Factory
from app.schemas.finance import (
    BudgetCreate,
    BudgetOut,
    CostCenterCreate,
    CostCenterOut,
    CostEntryCreate,
    CostEntryOut,
    InvoiceCreate,
    InvoiceOut,
    InvoicePaymentCreate,
)
from app.services.audit_service import log_audit
from app.services.finance_service import compute_financial_summary, compute_order_profitability

router = APIRouter(prefix="/finance", tags=["Financial Management"])


@router.get("/cost-centers", response_model=List[CostCenterOut])
def list_cost_centers(
    factory_id: Optional[int] = None,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    q = db.query(CostCenter)
    if factory_id:
        q = q.filter(CostCenter.factory_id == factory_id)
    return q.order_by(CostCenter.id.asc()).all()


@router.post("/cost-centers", response_model=CostCenterOut, status_code=status.HTTP_201_CREATED)
def create_cost_center(
    payload: CostCenterCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("admin:write")),
):
    if db.query(CostCenter).filter(CostCenter.code == payload.code).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cost center code already exists")
    if not db.query(Factory).filter(Factory.id == payload.factory_id).first():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Factory not found")
    cc = CostCenter(**payload.model_dump())
    db.add(cc)
    db.flush()
    log_audit(db, action="cost_center_created", entity_type="cost_center", entity_id=cc.id, user_id=current_user.id, username=current_user.username)
    db.commit()
    db.refresh(cc)
    return cc


@router.get("/cost-centers/{cc_id}/utilization")
def get_cost_center_utilization(
    cc_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Compare a cost center's recorded ledger spend by category against its monthly budget."""
    cc = db.query(CostCenter).filter(CostCenter.id == cc_id).first()
    if not cc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cost center not found")
    entries = db.query(ManufacturingCostEntry).filter(ManufacturingCostEntry.cost_center_id == cc_id).all()
    by_category: dict[str, float] = {}
    for e in entries:
        by_category[e.category] = round(by_category.get(e.category, 0.0) + e.amount_usd, 2)
    total_spend = round(sum(by_category.values()), 2)
    util_pct = round((total_spend / cc.monthly_budget_usd) * 100.0, 2) if cc.monthly_budget_usd > 0 else 0.0
    return {
        "cost_center_id": cc.id,
        "code": cc.code,
        "name": cc.name,
        "monthly_budget_usd": cc.monthly_budget_usd,
        "total_spend_usd": total_spend,
        "remaining_budget_usd": round(cc.monthly_budget_usd - total_spend, 2),
        "utilization_pct": util_pct,
        "spend_by_category": by_category,
    }


@router.get("/entries", response_model=List[CostEntryOut])
def list_cost_entries(
    cost_center_id: Optional[int] = None,
    category: Optional[str] = None,
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    q = db.query(ManufacturingCostEntry)
    if cost_center_id:
        q = q.filter(ManufacturingCostEntry.cost_center_id == cost_center_id)
    if category:
        q = q.filter(ManufacturingCostEntry.category == category)
    return q.order_by(ManufacturingCostEntry.recorded_at.desc()).limit(limit).all()


@router.post("/entries", response_model=CostEntryOut, status_code=status.HTTP_201_CREATED)
def create_cost_entry(
    payload: CostEntryCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("production:write")),
):
    if not db.query(CostCenter).filter(CostCenter.id == payload.cost_center_id).first():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cost center not found")
    entry = ManufacturingCostEntry(**payload.model_dump(), recorded_by=current_user.username)
    db.add(entry)
    db.flush()
    log_audit(
        db,
        action="cost_entry_recorded",
        entity_type="manufacturing_cost_entry",
        entity_id=entry.id,
        user_id=current_user.id,
        username=current_user.username,
        details={"category": payload.category, "amount_usd": payload.amount_usd},
    )
    db.commit()
    db.refresh(entry)
    return entry


@router.get("/budgets", response_model=List[BudgetOut])
def list_budgets(
    fiscal_period: Optional[str] = None,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    q = db.query(ProductionBudget)
    if fiscal_period:
        q = q.filter(ProductionBudget.fiscal_period == fiscal_period)
    return q.order_by(ProductionBudget.id.asc()).all()


@router.post("/budgets", response_model=BudgetOut, status_code=status.HTTP_201_CREATED)
def create_budget(
    payload: BudgetCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("admin:write")),
):
    if not db.query(CostCenter).filter(CostCenter.id == payload.cost_center_id).first():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cost center not found")
    dup = (
        db.query(ProductionBudget)
        .filter(
            ProductionBudget.fiscal_period == payload.fiscal_period,
            ProductionBudget.cost_center_id == payload.cost_center_id,
            ProductionBudget.category == payload.category,
        )
        .first()
    )
    if dup:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Budget already exists for period/cost center/category")
    budget = ProductionBudget(**payload.model_dump())
    db.add(budget)
    db.flush()
    log_audit(db, action="budget_created", entity_type="production_budget", entity_id=budget.id, user_id=current_user.id, username=current_user.username)
    db.commit()
    db.refresh(budget)
    return budget


@router.get("/summary")
def get_financial_summary(
    factory_id: Optional[int] = None,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    return compute_financial_summary(db, factory_id=factory_id)


@router.get("/profitability")
def get_order_profitability(
    factory_id: Optional[int] = None,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    return {"items": compute_order_profitability(db, factory_id=factory_id)}


@router.get("/budgets/alerts")
def get_budget_threshold_alerts(
    threshold_pct: float = Query(85.0, ge=10.0, le=100.0),
    factory_id: Optional[int] = None,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Identify budgets that exceeded allocation or crossed the utilization threshold percentage."""
    summary = compute_financial_summary(db, factory_id=factory_id)
    alerts = []
    for row in summary["budget_variance"]:
        allocated = row["allocated_usd"] or 1.0
        utilization_pct = round((row["actual_usd"] / allocated) * 100.0, 2)
        if utilization_pct >= threshold_pct or row["status"] == "over_budget":
            alerts.append(
                {
                    **row,
                    "utilization_pct": utilization_pct,
                    "alert_level": "critical" if row["status"] == "over_budget" else "warning",
                }
            )
    return {"threshold_pct": threshold_pct, "alert_count": len(alerts), "items": alerts}


@router.get("/invoices", response_model=List[InvoiceOut])
def list_invoices(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    customer_id: Optional[int] = None,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    q = db.query(CustomerInvoice)
    if status_filter:
        q = q.filter(CustomerInvoice.status == status_filter)
    if customer_id:
        q = q.filter(CustomerInvoice.customer_id == customer_id)
    return q.order_by(CustomerInvoice.due_date.asc()).all()


@router.post("/invoices", response_model=InvoiceOut, status_code=status.HTTP_201_CREATED)
def create_invoice(
    payload: InvoiceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("admin:write")),
):
    if not db.query(Customer).filter(Customer.id == payload.customer_id).first():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")
    if payload.customer_order_id and not db.query(CustomerOrder).filter(CustomerOrder.id == payload.customer_order_id).first():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer order not found")

    inv_num = f"INV-{datetime.now(timezone.utc).strftime('%y%m')}-{uuid.uuid4().hex[:5].upper()}"
    inv = CustomerInvoice(
        invoice_number=inv_num,
        customer_id=payload.customer_id,
        customer_order_id=payload.customer_order_id,
        amount_usd=payload.amount_usd,
        due_date=payload.due_date,
        notes=payload.notes,
    )
    db.add(inv)
    db.flush()
    log_audit(
        db,
        action="invoice_issued",
        entity_type="customer_invoice",
        entity_id=inv.id,
        user_id=current_user.id,
        username=current_user.username,
        details={"invoice_number": inv_num, "amount_usd": payload.amount_usd},
    )
    db.commit()
    db.refresh(inv)
    return inv


@router.post("/invoices/{invoice_id}/pay", response_model=InvoiceOut)
def record_invoice_payment(
    invoice_id: int,
    payload: InvoicePaymentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("admin:write")),
):
    inv = db.query(CustomerInvoice).filter(CustomerInvoice.id == invoice_id).first()
    if not inv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")
    if inv.status == "paid":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Invoice is already settled")

    inv.paid_amount_usd = round(min(inv.amount_usd, inv.paid_amount_usd + payload.payment_usd), 2)
    if inv.paid_amount_usd >= inv.amount_usd:
        inv.status = "paid"
        inv.paid_at = datetime.now(timezone.utc)
    else:
        inv.status = "partial"
    log_audit(
        db,
        action="invoice_payment_recorded",
        entity_type="customer_invoice",
        entity_id=inv.id,
        user_id=current_user.id,
        username=current_user.username,
        details={"payment_usd": payload.payment_usd, "status": inv.status},
    )
    db.commit()
    db.refresh(inv)
    return inv


@router.get("/aging")
def accounts_receivable_aging(db: Session = Depends(get_db), _current_user: User = Depends(get_current_user)):
    """Group open accounts receivable balances into standard aging buckets."""
    now = datetime.now(timezone.utc)
    buckets = {"current": 0.0, "1_30_days": 0.0, "31_60_days": 0.0, "over_60_days": 0.0}
    open_invoices = db.query(CustomerInvoice).filter(CustomerInvoice.status != "paid").all()

    for inv in open_invoices:
        balance = max(0.0, round(inv.amount_usd - inv.paid_amount_usd, 2))
        due = inv.due_date.replace(tzinfo=timezone.utc) if inv.due_date.tzinfo is None else inv.due_date
        days_past = (now - due).days
        if days_past <= 0:
            buckets["current"] = round(buckets["current"] + balance, 2)
        elif days_past <= 30:
            buckets["1_30_days"] = round(buckets["1_30_days"] + balance, 2)
        elif days_past <= 60:
            buckets["31_60_days"] = round(buckets["31_60_days"] + balance, 2)
        else:
            buckets["over_60_days"] = round(buckets["over_60_days"] + balance, 2)

    return {
        "open_invoice_count": len(open_invoices),
        "total_receivable_usd": round(sum(buckets.values()), 2),
        "buckets": buckets,
    }
