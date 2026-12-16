"""Production Planning, Scheduling, Products, and Batch Management APIs."""

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, UploadFile, File, status
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.security import get_current_user, require_permissions
from app.core.websocket import ws_manager
from app.models.auth import User
from app.models.machines import Machine
from app.models.organization import Factory
from app.models.production import Product, ProductionBatch, ProductionOrder, ProductionSchedule, RoutingStep
from app.schemas.common import PaginatedResponse, StatusMessage
from app.schemas.production import (
    ProductCreate,
    ProductOut,
    ProductUpdate,
    ProductionBatchCreate,
    ProductionBatchOut,
    ProductionOrderCreate,
    ProductionOrderOut,
    ProductionOrderUpdate,
    ProductionScheduleCreate,
    ProductionScheduleOut,
    RoutingStepCreate,
    RoutingStepOut,
)
from app.services.audit_service import log_audit
from app.services.backup_service import rows_to_csv_bytes

router = APIRouter(prefix="/production", tags=["Production Planning & Scheduling"])


def _serialize_order(order: ProductionOrder) -> ProductionOrderOut:
    return ProductionOrderOut(
        id=order.id,
        order_number=order.order_number,
        product_id=order.product_id,
        factory_id=order.factory_id,
        target_quantity=order.target_quantity,
        completed_quantity=order.completed_quantity,
        scrap_quantity=order.scrap_quantity,
        priority=order.priority,
        status=order.status,
        planned_start=order.planned_start,
        due_date=order.due_date,
        actual_start=order.actual_start,
        actual_end=order.actual_end,
        notes=order.notes,
        created_at=order.created_at,
        product_name=order.product.name if order.product else None,
        factory_name=order.factory.name if order.factory else None,
    )


@router.get("/products", response_model=List[ProductOut])
def list_products(
    search: Optional[str] = None,
    category: Optional[str] = None,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = db.query(Product)
    if search:
        like = f"%{search}%"
        query = query.filter((Product.sku.ilike(like)) | (Product.name.ilike(like)))
    if category:
        query = query.filter(Product.category == category)
    return query.order_by(Product.id.asc()).all()


@router.post("/products", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
def create_product(
    payload: ProductCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("production:write")),
):
    if db.query(Product).filter(Product.sku == payload.sku).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Product SKU already exists")
    product = Product(**payload.model_dump())
    db.add(product)
    db.flush()
    log_audit(
        db,
        action="product_created",
        entity_type="product",
        entity_id=product.id,
        user_id=current_user.id,
        username=current_user.username,
        details={"sku": product.sku},
    )
    db.commit()
    db.refresh(product)
    return product


@router.patch("/products/{product_id}", response_model=ProductOut)
def update_product(
    product_id: int,
    payload: ProductUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("production:write")),
):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(product, k, v)
    db.commit()
    db.refresh(product)
    return product


@router.get("/orders", response_model=PaginatedResponse[ProductionOrderOut])
def list_production_orders(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    priority: Optional[str] = None,
    factory_id: Optional[int] = None,
    search: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = db.query(ProductionOrder).options(joinedload(ProductionOrder.product), joinedload(ProductionOrder.factory))
    if status_filter:
        query = query.filter(ProductionOrder.status == status_filter)
    if priority:
        query = query.filter(ProductionOrder.priority == priority)
    if factory_id:
        query = query.filter(ProductionOrder.factory_id == factory_id)
    if search:
        query = query.filter(ProductionOrder.order_number.ilike(f"%{search}%"))
    total = query.count()
    items = query.order_by(ProductionOrder.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedResponse(
        items=[_serialize_order(o) for o in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, (total + page_size - 1) // page_size),
    )


@router.post("/orders", response_model=ProductionOrderOut, status_code=status.HTTP_201_CREATED)
def create_production_order(
    payload: ProductionOrderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("production:write")),
):
    if not db.query(Product).filter(Product.id == payload.product_id).first():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    if not db.query(Factory).filter(Factory.id == payload.factory_id).first():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Factory not found")

    order_num = payload.order_number or f"PO-{datetime.now(timezone.utc).strftime('%Y%m')}-{uuid.uuid4().hex[:5].upper()}"
    if db.query(ProductionOrder).filter(ProductionOrder.order_number == order_num).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Order number already exists")

    data = payload.model_dump(exclude={"order_number"})
    order = ProductionOrder(order_number=order_num, **data)
    db.add(order)
    db.flush()
    log_audit(
        db,
        action="production_order_created",
        entity_type="production_order",
        entity_id=order.id,
        user_id=current_user.id,
        username=current_user.username,
        details={"order_number": order.order_number, "target_quantity": order.target_quantity},
    )
    db.commit()
    order = (
        db.query(ProductionOrder)
        .options(joinedload(ProductionOrder.product), joinedload(ProductionOrder.factory))
        .filter(ProductionOrder.id == order.id)
        .first()
    )
    ws_manager.broadcast_sync("production_order_updated", {"order_number": order.order_number, "status": order.status})
    return _serialize_order(order)


@router.patch("/orders/{order_id}", response_model=ProductionOrderOut)
def update_production_order(
    order_id: int,
    payload: ProductionOrderUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("production:write")),
):
    order = db.query(ProductionOrder).filter(ProductionOrder.id == order_id).first()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Production order not found")

    data = payload.model_dump(exclude_unset=True)
    prev_status = order.status
    for k, v in data.items():
        setattr(order, k, v)

    now = datetime.now(timezone.utc)
    if order.status == "in_progress" and order.actual_start is None:
        order.actual_start = now
    if order.status == "completed" and prev_status != "completed":
        order.actual_end = now
        if order.completed_quantity == 0:
            order.completed_quantity = order.target_quantity
        if order.product:
            order.product.stock_quantity += order.completed_quantity

    log_audit(
        db,
        action="production_order_updated",
        entity_type="production_order",
        entity_id=order.id,
        user_id=current_user.id,
        username=current_user.username,
        details=data,
    )
    db.commit()
    order = (
        db.query(ProductionOrder)
        .options(joinedload(ProductionOrder.product), joinedload(ProductionOrder.factory))
        .filter(ProductionOrder.id == order.id)
        .first()
    )
    ws_manager.broadcast_sync(
        "production_order_updated",
        {"order_number": order.order_number, "status": order.status, "completed": order.completed_quantity},
    )
    return _serialize_order(order)


@router.delete("/orders/{order_id}", response_model=StatusMessage)
def delete_production_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("production:write")),
):
    order = db.query(ProductionOrder).filter(ProductionOrder.id == order_id).first()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Production order not found")
    num = order.order_number
    db.delete(order)
    log_audit(
        db,
        action="production_order_deleted",
        entity_type="production_order",
        entity_id=order_id,
        user_id=current_user.id,
        username=current_user.username,
        details={"order_number": num},
    )
    db.commit()
    return StatusMessage(message=f"Production order {num} deleted")


@router.get("/orders/{order_id}/timeline")
def get_order_timeline(
    order_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Return execution timeline, attainment percentage, machine schedules, and batches for an order."""
    order = (
        db.query(ProductionOrder)
        .options(
            joinedload(ProductionOrder.product),
            joinedload(ProductionOrder.factory),
            joinedload(ProductionOrder.schedules),
            joinedload(ProductionOrder.batches),
        )
        .filter(ProductionOrder.id == order_id)
        .first()
    )
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Production order not found")

    attainment_pct = round((order.completed_quantity / order.target_quantity) * 100.0, 2) if order.target_quantity else 0.0
    return {
        "order": _serialize_order(order),
        "attainment_pct": attainment_pct,
        "schedules": [ProductionScheduleOut.model_validate(s) for s in order.schedules],
        "batches": [ProductionBatchOut.model_validate(b) for b in order.batches],
    }


@router.get("/schedules", response_model=List[ProductionScheduleOut])
def list_schedules(
    production_order_id: Optional[int] = None,
    machine_id: Optional[int] = None,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = db.query(ProductionSchedule)
    if production_order_id:
        query = query.filter(ProductionSchedule.production_order_id == production_order_id)
    if machine_id:
        query = query.filter(ProductionSchedule.machine_id == machine_id)
    return query.order_by(ProductionSchedule.scheduled_start.asc()).all()


@router.post("/schedules", response_model=ProductionScheduleOut, status_code=status.HTTP_201_CREATED)
def create_schedule(
    payload: ProductionScheduleCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("production:write")),
):
    order = db.query(ProductionOrder).filter(ProductionOrder.id == payload.production_order_id).first()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Production order not found")
    machine = db.query(Machine).filter(Machine.id == payload.machine_id).first()
    if not machine:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Machine not found")

    if payload.scheduled_end <= payload.scheduled_start:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="scheduled_end must be after scheduled_start")

    req_start = payload.scheduled_start.replace(tzinfo=timezone.utc) if payload.scheduled_start.tzinfo is None else payload.scheduled_start
    req_end = payload.scheduled_end.replace(tzinfo=timezone.utc) if payload.scheduled_end.tzinfo is None else payload.scheduled_end
    existing_scheds = (
        db.query(ProductionSchedule)
        .filter(ProductionSchedule.machine_id == payload.machine_id, ProductionSchedule.status != "cancelled")
        .all()
    )
    for ex in existing_scheds:
        ex_start = ex.scheduled_start.replace(tzinfo=timezone.utc) if ex.scheduled_start.tzinfo is None else ex.scheduled_start
        ex_end = ex.scheduled_end.replace(tzinfo=timezone.utc) if ex.scheduled_end.tzinfo is None else ex.scheduled_end
        if ex_start < req_end and ex_end > req_start:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Machine already has an overlapping schedule in this window")

    hours = max((payload.scheduled_end - payload.scheduled_start).total_seconds() / 3600.0, 1.0)
    capacity = max(machine.rated_capacity_per_hour * hours, 1.0)
    impact = round(min(100.0, (payload.allocated_units / capacity) * 100.0), 1)

    sched = ProductionSchedule(
        **payload.model_dump(),
        status="scheduled",
        utilization_impact_pct=impact,
    )
    if order.status == "planned":
        order.status = "scheduled"
    db.add(sched)
    log_audit(
        db,
        action="production_scheduled",
        entity_type="production_schedule",
        user_id=current_user.id,
        username=current_user.username,
        details={"order_id": order.id, "machine_id": machine.id, "allocated_units": payload.allocated_units},
    )
    db.commit()
    db.refresh(sched)
    return sched


@router.get("/batches", response_model=List[ProductionBatchOut])
def list_batches(
    production_order_id: Optional[int] = None,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = db.query(ProductionBatch)
    if production_order_id:
        query = query.filter(ProductionBatch.production_order_id == production_order_id)
    if status_filter:
        query = query.filter(ProductionBatch.status == status_filter)
    return query.order_by(ProductionBatch.manufactured_at.desc()).all()


@router.post("/batches", response_model=ProductionBatchOut, status_code=status.HTTP_201_CREATED)
def create_batch(
    payload: ProductionBatchCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("production:write")),
):
    order = db.query(ProductionOrder).filter(ProductionOrder.id == payload.production_order_id).first()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Production order not found")

    batch_num = payload.batch_number or f"BAT-{datetime.now(timezone.utc).strftime('%y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
    batch = ProductionBatch(
        batch_number=batch_num,
        production_order_id=payload.production_order_id,
        quantity_produced=payload.quantity_produced,
        quantity_rejected=payload.quantity_rejected,
        status=payload.status,
        manufactured_at=payload.manufactured_at or datetime.now(timezone.utc),
        raw_material_lot=payload.raw_material_lot,
    )
    db.add(batch)
    order.completed_quantity += payload.quantity_produced
    order.scrap_quantity += payload.quantity_rejected
    if order.completed_quantity >= order.target_quantity:
        order.status = "completed"
        order.actual_end = datetime.now(timezone.utc)
    elif order.status in ("planned", "scheduled"):
        order.status = "in_progress"
        order.actual_start = order.actual_start or datetime.now(timezone.utc)

    db.flush()
    log_audit(
        db,
        action="batch_recorded",
        entity_type="production_batch",
        entity_id=batch.id,
        user_id=current_user.id,
        username=current_user.username,
        details={"batch_number": batch.batch_number, "produced": batch.quantity_produced},
    )
    db.commit()
    db.refresh(batch)
    return batch


ALLOWED_BATCH_TRANSITIONS = {
    "in_production": {"qc_pending", "quarantined"},
    "qc_pending": {"approved", "quarantined", "in_production"},
    "quarantined": {"qc_pending", "approved"},
    "approved": {"quarantined"},
}


@router.patch("/batches/{batch_id}/status", response_model=ProductionBatchOut)
def transition_batch_status(
    batch_id: int,
    new_status: str = Query(..., alias="status", pattern="^(in_production|qc_pending|approved|quarantined)$"),
    reason: Optional[str] = Query(default=None, max_length=255),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("production:write")),
):
    """Transition a production batch through validated QC lifecycle states with audit trail."""
    batch = db.query(ProductionBatch).filter(ProductionBatch.id == batch_id).first()
    if not batch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Production batch not found")

    if new_status == batch.status:
        return batch

    allowed = ALLOWED_BATCH_TRANSITIONS.get(batch.status, set())
    if new_status not in allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot transition batch from '{batch.status}' to '{new_status}'",
        )

    previous_status = batch.status
    batch.status = new_status
    log_audit(
        db,
        action="batch_status_transition",
        entity_type="production_batch",
        entity_id=batch.id,
        user_id=current_user.id,
        username=current_user.username,
        details={"from": previous_status, "to": new_status, "reason": reason},
    )
    db.commit()
    db.refresh(batch)
    return batch


@router.get("/capacity")
def get_capacity_plan(
    factory_id: Optional[int] = None,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Compare factory daily capacity against active scheduled load."""
    factories = db.query(Factory).all() if not factory_id else db.query(Factory).filter(Factory.id == factory_id).all()
    results = []
    for f in factories:
        orders = (
            db.query(ProductionOrder)
            .filter(ProductionOrder.factory_id == f.id, ProductionOrder.status.in_(["planned", "scheduled", "in_progress"]))
            .all()
        )
        remaining_units = sum(max(0, o.target_quantity - o.completed_quantity) for o in orders)
        machines = db.query(Machine).filter(Machine.factory_id == f.id).all()
        hourly_cap = sum(m.rated_capacity_per_hour for m in machines if m.status != "down")
        daily_machine_cap = hourly_cap * 16  # 2 active shifts/day
        effective_cap = min(f.daily_capacity_units, daily_machine_cap) if daily_machine_cap > 0 else f.daily_capacity_units
        load_days = round(remaining_units / effective_cap, 2) if effective_cap > 0 else 0.0
        results.append(
            {
                "factory_id": f.id,
                "factory_name": f.name,
                "daily_capacity_units": effective_cap,
                "remaining_backlog_units": remaining_units,
                "estimated_days_to_clear": load_days,
                "capacity_utilization_pct": round(min(100.0, (remaining_units / max(effective_cap * 5, 1)) * 100.0), 1),
            }
        )
    return {"items": results}


@router.get("/orders/export/csv")
def export_orders_csv(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Export all production orders as downloadable CSV."""
    orders = db.query(ProductionOrder).options(joinedload(ProductionOrder.product)).order_by(ProductionOrder.id.asc()).all()
    headers = ["Order Number", "Product", "Factory ID", "Target Qty", "Completed Qty", "Scrap Qty", "Priority", "Status", "Due Date"]
    rows = [
        [
            o.order_number,
            o.product.name if o.product else o.product_id,
            o.factory_id,
            o.target_quantity,
            o.completed_quantity,
            o.scrap_quantity,
            o.priority,
            o.status,
            o.due_date.isoformat(),
        ]
        for o in orders
    ]
    data = rows_to_csv_bytes(headers, rows)
    return Response(
        content=data,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=production_orders.csv"},
    )


@router.post("/orders/import/csv")
async def import_orders_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("production:write")),
):
    """Bulk import production orders from CSV (columns: product_sku,factory_id,target_quantity,priority,due_date)."""
    import csv
    import io

    content = (await file.read()).decode("utf-8")
    reader = csv.DictReader(io.StringIO(content))
    created = 0
    errors = []
    for idx, row in enumerate(reader, start=1):
        product = db.query(Product).filter(Product.sku == row.get("product_sku", "").strip()).first()
        if not product:
            errors.append(f"Row {idx}: unknown product_sku '{row.get('product_sku')}'")
            continue
        order = ProductionOrder(
            order_number=f"IMP-{datetime.now(timezone.utc).strftime('%m%d')}-{uuid.uuid4().hex[:5].upper()}",
            product_id=product.id,
            factory_id=int(row.get("factory_id", 1)),
            target_quantity=int(row.get("target_quantity", 100)),
            priority=row.get("priority", "normal"),
            status="planned",
            planned_start=datetime.now(timezone.utc),
            due_date=datetime.fromisoformat(row["due_date"]) if row.get("due_date") else datetime.now(timezone.utc),
        )
        db.add(order)
        created += 1
    log_audit(
        db,
        action="production_orders_bulk_imported",
        entity_type="production_order",
        user_id=current_user.id,
        username=current_user.username,
        details={"created": created, "error_count": len(errors)},
    )
    db.commit()
    return {"imported_count": created, "errors": errors}


@router.get("/analytics/scrap")
def get_production_scrap_analytics(
    factory_id: Optional[int] = None,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Aggregate production scrap rate, financial scrap loss, and top scrap orders."""
    q = db.query(ProductionOrder).options(joinedload(ProductionOrder.product))
    if factory_id:
        q = q.filter(ProductionOrder.factory_id == factory_id)
    orders = q.all()

    total_produced = sum(o.completed_quantity for o in orders)
    total_scrap = sum(o.scrap_quantity for o in orders)
    denom = total_produced + total_scrap
    scrap_rate_pct = round((total_scrap / denom) * 100.0, 2) if denom > 0 else 0.0

    order_rows = []
    total_scrap_cost = 0.0
    for o in orders:
        unit_cost = o.product.unit_cost if o.product else 0.0
        cost = round(o.scrap_quantity * unit_cost, 2)
        total_scrap_cost += cost
        if o.scrap_quantity > 0:
            order_rows.append(
                {
                    "order_number": o.order_number,
                    "product_name": o.product.name if o.product else f"#{o.product_id}",
                    "completed_quantity": o.completed_quantity,
                    "scrap_quantity": o.scrap_quantity,
                    "scrap_cost_usd": cost,
                }
            )
    order_rows.sort(key=lambda r: -r["scrap_cost_usd"])
    return {
        "total_completed_units": total_produced,
        "total_scrap_units": total_scrap,
        "scrap_rate_pct": scrap_rate_pct,
        "total_scrap_cost_usd": round(total_scrap_cost, 2),
        "top_scrap_orders": order_rows[:10],
    }


@router.get("/products/{product_id}/routing", response_model=List[RoutingStepOut])
def get_product_routing(
    product_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    if not db.query(Product).filter(Product.id == product_id).first():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return db.query(RoutingStep).filter(RoutingStep.product_id == product_id).order_by(RoutingStep.sequence_no.asc()).all()


@router.post("/products/{product_id}/routing", response_model=RoutingStepOut, status_code=status.HTTP_201_CREATED)
def add_product_routing_step(
    product_id: int,
    payload: RoutingStepCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("production:write")),
):
    if not db.query(Product).filter(Product.id == product_id).first():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    step = RoutingStep(product_id=product_id, **payload.model_dump())
    db.add(step)
    log_audit(
        db,
        action="routing_step_created",
        entity_type="routing_step",
        user_id=current_user.id,
        username=current_user.username,
        details={"product_id": product_id, "operation": payload.operation_name, "seq": payload.sequence_no},
    )
    db.commit()
    db.refresh(step)
    return step


@router.get("/orders/{order_id}/cycle-estimate")
def get_order_cycle_estimate(
    order_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Estimate setup and runtime hours for a production order from its product routing."""
    order = db.query(ProductionOrder).options(joinedload(ProductionOrder.product)).filter(ProductionOrder.id == order_id).first()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Production order not found")

    steps = db.query(RoutingStep).filter(RoutingStep.product_id == order.product_id).order_by(RoutingStep.sequence_no.asc()).all()
    if steps:
        total_setup_min = round(sum(s.setup_minutes for s in steps), 2)
        run_per_unit_min = round(sum(s.run_minutes_per_unit for s in steps), 2)
        source = "routing_steps"
    else:
        total_setup_min = 0.0
        run_per_unit_min = order.product.standard_cycle_time_min if order.product else 2.5
        source = "product_standard_cycle"

    total_run_min = round(run_per_unit_min * order.target_quantity, 2)
    total_hours = round((total_setup_min + total_run_min) / 60.0, 2)
    return {
        "order_id": order.id,
        "order_number": order.order_number,
        "target_quantity": order.target_quantity,
        "routing_step_count": len(steps),
        "source": source,
        "total_setup_minutes": total_setup_min,
        "run_minutes_per_unit": run_per_unit_min,
        "total_estimated_hours": total_hours,
    }
