"""Customer & Sales Order Management APIs."""

import uuid
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.security import get_current_user, require_permissions
from app.models.auth import User
from app.models.customers import Customer, CustomerOrder, CustomerOrderItem
from app.models.production import Product
from app.schemas.customers import (
    CustomerCreate,
    CustomerOrderCreate,
    CustomerOrderOut,
    CustomerOrderUpdate,
    CustomerOut,
    CustomerUpdate,
)
from app.services.audit_service import log_audit

router = APIRouter(prefix="/customers", tags=["Customers & Order Management"])


@router.get("", response_model=List[CustomerOut])
def list_customers(
    search: Optional[str] = None,
    tier: Optional[str] = None,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = db.query(Customer)
    if search:
        like = f"%{search}%"
        query = query.filter((Customer.name.ilike(like)) | (Customer.customer_code.ilike(like)))
    if tier:
        query = query.filter(Customer.tier == tier)
    return query.order_by(Customer.id.asc()).all()


@router.post("", response_model=CustomerOut, status_code=status.HTTP_201_CREATED)
def create_customer(
    payload: CustomerCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("customers:write")),
):
    if db.query(Customer).filter(Customer.customer_code == payload.customer_code).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Customer code already exists")
    cust = Customer(**payload.model_dump())
    db.add(cust)
    log_audit(db, action="customer_created", entity_type="customer", user_id=current_user.id, username=current_user.username)
    db.commit()
    db.refresh(cust)
    return cust


@router.patch("/{customer_id}", response_model=CustomerOut)
def update_customer(
    customer_id: int,
    payload: CustomerUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("customers:write")),
):
    cust = db.query(Customer).filter(Customer.id == customer_id).first()
    if not cust:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(cust, k, v)
    log_audit(
        db,
        action="customer_updated",
        entity_type="customer",
        entity_id=cust.id,
        user_id=current_user.id,
        username=current_user.username,
        details=data,
    )
    db.commit()
    db.refresh(cust)
    return cust


@router.get("/orders", response_model=List[CustomerOrderOut])
def list_customer_orders(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    priority: Optional[str] = None,
    customer_id: Optional[int] = None,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = db.query(CustomerOrder).options(joinedload(CustomerOrder.items))
    if status_filter:
        query = query.filter(CustomerOrder.status == status_filter)
    if priority:
        query = query.filter(CustomerOrder.priority == priority)
    if customer_id:
        query = query.filter(CustomerOrder.customer_id == customer_id)
    return query.order_by(CustomerOrder.delivery_due_date.asc()).all()


@router.post("/orders", response_model=CustomerOrderOut, status_code=status.HTTP_201_CREATED)
def create_customer_order(
    payload: CustomerOrderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("customers:write")),
):
    if not db.query(Customer).filter(Customer.id == payload.customer_id).first():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")

    order_num = payload.order_number or f"CO-{datetime.now(timezone.utc).strftime('%y%m')}-{uuid.uuid4().hex[:5].upper()}"
    now = datetime.now(timezone.utc)
    order = CustomerOrder(
        order_number=order_num,
        customer_id=payload.customer_id,
        priority=payload.priority,
        status="confirmed",
        total_amount=0.0,
        order_date=now,
        delivery_due_date=payload.delivery_due_date,
        notes=payload.notes,
    )
    db.add(order)
    db.flush()

    total = 0.0
    for line in payload.items:
        prod = db.query(Product).filter(Product.id == line.product_id).first()
        if not prod:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Product #{line.product_id} not found")
        price = line.unit_price if line.unit_price is not None else prod.unit_price
        total += price * line.quantity
        db.add(CustomerOrderItem(customer_order_id=order.id, product_id=prod.id, quantity=line.quantity, unit_price=price))

    order.total_amount = round(total, 2)
    log_audit(
        db,
        action="customer_order_created",
        entity_type="customer_order",
        entity_id=order.id,
        user_id=current_user.id,
        username=current_user.username,
        details={"order_number": order.order_number, "total_amount": order.total_amount},
    )
    db.commit()
    return db.query(CustomerOrder).options(joinedload(CustomerOrder.items)).filter(CustomerOrder.id == order.id).first()


@router.patch("/orders/{order_id}", response_model=CustomerOrderOut)
def update_customer_order(
    order_id: int,
    payload: CustomerOrderUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("customers:write")),
):
    order = db.query(CustomerOrder).filter(CustomerOrder.id == order_id).first()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer order not found")
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(order, k, v)
    if order.status == "delivered" and order.delivered_at is None:
        order.delivered_at = datetime.now(timezone.utc)
    log_audit(
        db,
        action="customer_order_updated",
        entity_type="customer_order",
        entity_id=order.id,
        user_id=current_user.id,
        username=current_user.username,
        details=data,
    )
    db.commit()
    return db.query(CustomerOrder).options(joinedload(CustomerOrder.items)).filter(CustomerOrder.id == order.id).first()


@router.post("/orders/{order_id}/cancel", response_model=CustomerOrderOut)
def cancel_customer_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("customers:write")),
):
    """Cancel a customer order unless it has already been delivered or cancelled."""
    order = db.query(CustomerOrder).options(joinedload(CustomerOrder.items)).filter(CustomerOrder.id == order_id).first()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer order not found")
    if order.status in ("delivered", "cancelled"):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Cannot cancel order in '{order.status}' status")

    order.status = "cancelled"
    log_audit(
        db,
        action="customer_order_cancelled",
        entity_type="customer_order",
        entity_id=order.id,
        user_id=current_user.id,
        username=current_user.username,
        details={"order_number": order.order_number},
    )
    db.commit()
    return db.query(CustomerOrder).options(joinedload(CustomerOrder.items)).filter(CustomerOrder.id == order.id).first()


@router.get("/reports/summary")
def customer_reports_summary(db: Session = Depends(get_db), _current_user: User = Depends(get_current_user)):
    customers = db.query(Customer).all()
    orders = db.query(CustomerOrder).all()
    delivered = [o for o in orders if o.status == "delivered"]
    on_time = 0
    for o in delivered:
        if o.delivered_at and o.delivered_at <= o.delivery_due_date:
            on_time += 1
    return {
        "total_customers": len(customers),
        "total_orders": len(orders),
        "total_revenue_usd": round(sum(o.total_amount for o in orders if o.status != "cancelled"), 2),
        "on_time_delivery_pct": round((on_time / len(delivered)) * 100.0, 2) if delivered else 100.0,
    }


@router.get("/reports/by-tier")
def customer_revenue_by_tier(db: Session = Depends(get_db), _current_user: User = Depends(get_current_user)):
    """Aggregate customer accounts, active order counts, and revenue by customer tier."""
    customers = db.query(Customer).all()
    orders = db.query(CustomerOrder).filter(CustomerOrder.status != "cancelled").all()
    cust_tier = {c.id: c.tier for c in customers}

    buckets: dict[str, dict] = {}
    for c in customers:
        buckets.setdefault(c.tier, {"tier": c.tier, "customer_count": 0, "order_count": 0, "revenue_usd": 0.0})
        buckets[c.tier]["customer_count"] += 1

    for o in orders:
        tier = cust_tier.get(o.customer_id, "standard")
        buckets.setdefault(tier, {"tier": tier, "customer_count": 0, "order_count": 0, "revenue_usd": 0.0})
        buckets[tier]["order_count"] += 1
        buckets[tier]["revenue_usd"] = round(buckets[tier]["revenue_usd"] + o.total_amount, 2)

    return {"items": sorted(buckets.values(), key=lambda x: -x["revenue_usd"])}


@router.get("/reports/sla-risk")
def customer_sla_and_credit_risk(db: Session = Depends(get_db), _current_user: User = Depends(get_current_user)):
    """Identify overdue/at-risk customer orders and customers exceeding 85% credit utilization."""
    now = datetime.now(timezone.utc)
    horizon = now + timedelta(hours=48)
    customers = db.query(Customer).all()
    open_orders = (
        db.query(CustomerOrder)
        .filter(CustomerOrder.status.notin_(["delivered", "cancelled"]))
        .all()
    )

    overdue_orders = []
    at_risk_orders = []
    open_exposure: dict[int, float] = {}
    for o in open_orders:
        open_exposure[o.customer_id] = open_exposure.get(o.customer_id, 0.0) + o.total_amount
        due = o.delivery_due_date.replace(tzinfo=timezone.utc) if o.delivery_due_date.tzinfo is None else o.delivery_due_date
        if due < now:
            overdue_orders.append({"order_number": o.order_number, "customer_id": o.customer_id, "due": due.isoformat(), "amount": o.total_amount})
        elif due <= horizon:
            at_risk_orders.append({"order_number": o.order_number, "customer_id": o.customer_id, "due": due.isoformat(), "amount": o.total_amount})

    credit_alerts = []
    for c in customers:
        exposure = round(open_exposure.get(c.id, 0.0), 2)
        util_pct = round((exposure / c.credit_limit_usd) * 100.0, 2) if c.credit_limit_usd > 0 else 0.0
        if util_pct >= 85.0:
            credit_alerts.append(
                {
                    "customer_id": c.id,
                    "customer_name": c.name,
                    "credit_limit_usd": c.credit_limit_usd,
                    "open_exposure_usd": exposure,
                    "utilization_pct": util_pct,
                }
            )
    return {
        "overdue_order_count": len(overdue_orders),
        "at_risk_48h_count": len(at_risk_orders),
        "credit_alert_count": len(credit_alerts),
        "overdue_orders": overdue_orders,
        "at_risk_orders": at_risk_orders,
        "credit_alerts": credit_alerts,
    }
