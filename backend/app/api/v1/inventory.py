"""Inventory, Warehouse, Supplier, Stock Movement, and Purchase Order APIs."""

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.security import get_current_user, require_permissions
from app.models.auth import User
from app.models.inventory import (
    InventoryItem,
    PurchaseOrder,
    PurchaseOrderItem,
    RawMaterial,
    StockMovement,
    StockTransfer,
    Supplier,
    SupplierQuote,
    Warehouse,
)
from app.schemas.inventory import (
    InventoryItemCreate,
    InventoryItemOut,
    PurchaseOrderCreate,
    PurchaseOrderOut,
    RawMaterialCreate,
    RawMaterialOut,
    StockMovementCreate,
    StockMovementOut,
    StockTransferCreate,
    StockTransferOut,
    SupplierQuoteCreate,
    SupplierQuoteOut,
    SupplierCreate,
    SupplierOut,
    WarehouseCreate,
    WarehouseOut,
)
from app.services.alert_service import emit_notification
from app.services.audit_service import log_audit

router = APIRouter(prefix="/inventory", tags=["Inventory & Warehouse Management"])


def _serialize_inv(item: InventoryItem) -> InventoryItemOut:
    mat = item.raw_material
    wh = item.warehouse
    is_low = bool(mat and item.quantity_on_hand <= mat.reorder_point)
    return InventoryItemOut(
        id=item.id,
        warehouse_id=item.warehouse_id,
        raw_material_id=item.raw_material_id,
        quantity_on_hand=item.quantity_on_hand,
        reserved_quantity=item.reserved_quantity,
        bin_location=item.bin_location,
        material_sku=mat.sku if mat else None,
        material_name=mat.name if mat else None,
        warehouse_name=wh.name if wh else None,
        reorder_point=mat.reorder_point if mat else None,
        unit_cost=mat.unit_cost if mat else None,
        is_low_stock=is_low,
    )


@router.get("/warehouses", response_model=List[WarehouseOut])
def list_warehouses(db: Session = Depends(get_db), _current_user: User = Depends(get_current_user)):
    return db.query(Warehouse).order_by(Warehouse.id.asc()).all()


@router.post("/warehouses", response_model=WarehouseOut, status_code=status.HTTP_201_CREATED)
def create_warehouse(
    payload: WarehouseCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("inventory:write")),
):
    if db.query(Warehouse).filter(Warehouse.code == payload.code).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Warehouse code already exists")
    wh = Warehouse(**payload.model_dump())
    db.add(wh)
    log_audit(db, action="warehouse_created", entity_type="warehouse", user_id=current_user.id, username=current_user.username)
    db.commit()
    db.refresh(wh)
    return wh


@router.get("/suppliers", response_model=List[SupplierOut])
def list_suppliers(db: Session = Depends(get_db), _current_user: User = Depends(get_current_user)):
    return db.query(Supplier).order_by(Supplier.id.asc()).all()


@router.post("/suppliers", response_model=SupplierOut, status_code=status.HTTP_201_CREATED)
def create_supplier(
    payload: SupplierCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("inventory:write")),
):
    if db.query(Supplier).filter(Supplier.code == payload.code).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Supplier code already exists")
    sup = Supplier(**payload.model_dump())
    db.add(sup)
    log_audit(db, action="supplier_created", entity_type="supplier", user_id=current_user.id, username=current_user.username)
    db.commit()
    db.refresh(sup)
    return sup


@router.get("/materials", response_model=List[RawMaterialOut])
def list_materials(
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = db.query(RawMaterial)
    if search:
        like = f"%{search}%"
        query = query.filter((RawMaterial.sku.ilike(like)) | (RawMaterial.name.ilike(like)))
    return query.order_by(RawMaterial.id.asc()).all()


@router.post("/materials", response_model=RawMaterialOut, status_code=status.HTTP_201_CREATED)
def create_material(
    payload: RawMaterialCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("inventory:write")),
):
    if db.query(RawMaterial).filter(RawMaterial.sku == payload.sku).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Material SKU already exists")
    mat = RawMaterial(**payload.model_dump())
    db.add(mat)
    log_audit(db, action="raw_material_created", entity_type="raw_material", user_id=current_user.id, username=current_user.username)
    db.commit()
    db.refresh(mat)
    return mat


@router.get("/items", response_model=List[InventoryItemOut])
def list_inventory_items(
    warehouse_id: Optional[int] = None,
    low_stock_only: bool = False,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = db.query(InventoryItem).options(joinedload(InventoryItem.raw_material), joinedload(InventoryItem.warehouse))
    if warehouse_id:
        query = query.filter(InventoryItem.warehouse_id == warehouse_id)
    items = [_serialize_inv(i) for i in query.order_by(InventoryItem.id.asc()).all()]
    if low_stock_only:
        items = [i for i in items if i.is_low_stock]
    return items


@router.post("/items", response_model=InventoryItemOut, status_code=status.HTTP_201_CREATED)
def create_inventory_item(
    payload: InventoryItemCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("inventory:write")),
):
    existing = (
        db.query(InventoryItem)
        .filter(
            InventoryItem.warehouse_id == payload.warehouse_id,
            InventoryItem.raw_material_id == payload.raw_material_id,
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Material already stocked in this warehouse")
    item = InventoryItem(**payload.model_dump(), last_counted_at=datetime.now(timezone.utc))
    db.add(item)
    db.flush()
    if payload.quantity_on_hand > 0:
        db.add(
            StockMovement(
                inventory_item_id=item.id,
                movement_type="inbound",
                quantity=payload.quantity_on_hand,
                reference_number="INIT",
                notes="Initial stock allocation",
                performed_by=current_user.username,
            )
        )
    db.commit()
    item = (
        db.query(InventoryItem)
        .options(joinedload(InventoryItem.raw_material), joinedload(InventoryItem.warehouse))
        .filter(InventoryItem.id == item.id)
        .first()
    )
    return _serialize_inv(item)


@router.get("/movements", response_model=List[StockMovementOut])
def list_stock_movements(
    inventory_item_id: Optional[int] = None,
    movement_type: Optional[str] = None,
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = db.query(StockMovement)
    if inventory_item_id:
        query = query.filter(StockMovement.inventory_item_id == inventory_item_id)
    if movement_type:
        query = query.filter(StockMovement.movement_type == movement_type)
    return query.order_by(StockMovement.created_at.desc()).limit(limit).all()


@router.post("/movements", response_model=StockMovementOut, status_code=status.HTTP_201_CREATED)
def record_stock_movement(
    payload: StockMovementCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("inventory:write")),
):
    item = (
        db.query(InventoryItem)
        .options(joinedload(InventoryItem.raw_material), joinedload(InventoryItem.warehouse))
        .filter(InventoryItem.id == payload.inventory_item_id)
        .first()
    )
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inventory item not found")

    if payload.movement_type in ("outbound", "consumption"):
        if item.quantity_on_hand < payload.quantity:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Insufficient stock on hand")
        item.quantity_on_hand -= payload.quantity
    elif payload.movement_type == "inbound":
        item.quantity_on_hand += payload.quantity
    elif payload.movement_type == "adjustment":
        item.quantity_on_hand = payload.quantity

    movement = StockMovement(
        inventory_item_id=item.id,
        movement_type=payload.movement_type,
        quantity=payload.quantity,
        reference_number=payload.reference_number,
        notes=payload.notes,
        performed_by=current_user.username,
    )
    db.add(movement)
    if item.raw_material and item.quantity_on_hand <= item.raw_material.reorder_point:
        emit_notification(
            db,
            category="low_inventory",
            severity="warning",
            title=f"Low Stock Alert: {item.raw_material.name}",
            message=f"Stock dropped to {item.quantity_on_hand:.1f} {item.raw_material.unit} in {item.warehouse.name}.",
            entity_type="inventory_item",
            entity_id=str(item.id),
        )
    log_audit(
        db,
        action="stock_movement_recorded",
        entity_type="inventory_item",
        entity_id=item.id,
        user_id=current_user.id,
        username=current_user.username,
        details={"type": payload.movement_type, "quantity": payload.quantity},
    )
    db.commit()
    db.refresh(movement)
    return movement


@router.get("/purchase-orders", response_model=List[PurchaseOrderOut])
def list_purchase_orders(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = db.query(PurchaseOrder).options(joinedload(PurchaseOrder.items))
    if status_filter:
        query = query.filter(PurchaseOrder.status == status_filter)
    return query.order_by(PurchaseOrder.created_at.desc()).all()


@router.post("/purchase-orders", response_model=PurchaseOrderOut, status_code=status.HTTP_201_CREATED)
def create_purchase_order(
    payload: PurchaseOrderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("inventory:write")),
):
    po_num = payload.po_number or f"PUR-{datetime.now(timezone.utc).strftime('%y%m')}-{uuid.uuid4().hex[:5].upper()}"
    total = sum(i.quantity * i.unit_cost for i in payload.items)
    po = PurchaseOrder(
        po_number=po_num,
        supplier_id=payload.supplier_id,
        warehouse_id=payload.warehouse_id,
        status="ordered",
        total_amount=round(total, 2),
        expected_delivery=payload.expected_delivery,
        notes=payload.notes,
    )
    db.add(po)
    db.flush()
    for line in payload.items:
        db.add(
            PurchaseOrderItem(
                purchase_order_id=po.id,
                raw_material_id=line.raw_material_id,
                quantity=line.quantity,
                unit_cost=line.unit_cost,
            )
        )
    log_audit(
        db,
        action="purchase_order_created",
        entity_type="purchase_order",
        entity_id=po.id,
        user_id=current_user.id,
        username=current_user.username,
        details={"po_number": po.po_number, "total_amount": po.total_amount},
    )
    db.commit()
    return db.query(PurchaseOrder).options(joinedload(PurchaseOrder.items)).filter(PurchaseOrder.id == po.id).first()


@router.post("/purchase-orders/{po_id}/receive", response_model=PurchaseOrderOut)
def receive_purchase_order(
    po_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("inventory:write")),
):
    """Receive a purchase order, updating warehouse stock and creating inbound ledger movements."""
    po = db.query(PurchaseOrder).options(joinedload(PurchaseOrder.items)).filter(PurchaseOrder.id == po_id).first()
    if not po:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Purchase order not found")
    if po.status == "received":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Purchase order already received")

    for line in po.items:
        inv = (
            db.query(InventoryItem)
            .filter(InventoryItem.warehouse_id == po.warehouse_id, InventoryItem.raw_material_id == line.raw_material_id)
            .first()
        )
        if not inv:
            inv = InventoryItem(
                warehouse_id=po.warehouse_id,
                raw_material_id=line.raw_material_id,
                quantity_on_hand=0.0,
                bin_location="RCV-01",
            )
            db.add(inv)
            db.flush()
        inv.quantity_on_hand += line.quantity
        db.add(
            StockMovement(
                inventory_item_id=inv.id,
                movement_type="inbound",
                quantity=line.quantity,
                reference_number=po.po_number,
                notes=f"Received PO {po.po_number}",
                performed_by=current_user.username,
            )
        )
    po.status = "received"
    po.received_at = datetime.now(timezone.utc)
    log_audit(
        db,
        action="purchase_order_received",
        entity_type="purchase_order",
        entity_id=po.id,
        user_id=current_user.id,
        username=current_user.username,
        details={"po_number": po.po_number},
    )
    db.commit()
    return db.query(PurchaseOrder).options(joinedload(PurchaseOrder.items)).filter(PurchaseOrder.id == po.id).first()


@router.post("/purchase-orders/{po_id}/cancel", response_model=PurchaseOrderOut)
def cancel_purchase_order(
    po_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("inventory:write")),
):
    """Cancel an open or draft purchase order before warehouse receipt."""
    po = db.query(PurchaseOrder).options(joinedload(PurchaseOrder.items)).filter(PurchaseOrder.id == po_id).first()
    if not po:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Purchase order not found")
    if po.status in ("received", "cancelled"):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Cannot cancel purchase order in '{po.status}' status")

    po.status = "cancelled"
    log_audit(
        db,
        action="purchase_order_cancelled",
        entity_type="purchase_order",
        entity_id=po.id,
        user_id=current_user.id,
        username=current_user.username,
        details={"po_number": po.po_number},
    )
    db.commit()
    return db.query(PurchaseOrder).options(joinedload(PurchaseOrder.items)).filter(PurchaseOrder.id == po.id).first()


@router.get("/valuation")
def get_inventory_valuation(db: Session = Depends(get_db), _current_user: User = Depends(get_current_user)):
    """Compute inventory valuation grouped by warehouse and material category."""
    items = db.query(InventoryItem).options(joinedload(InventoryItem.raw_material), joinedload(InventoryItem.warehouse)).all()
    total_value = 0.0
    by_warehouse = {}
    by_category = {}
    for item in items:
        mat = item.raw_material
        wh = item.warehouse
        if not mat or not wh:
            continue
        val = item.quantity_on_hand * mat.unit_cost
        total_value += val
        by_warehouse[wh.name] = round(by_warehouse.get(wh.name, 0.0) + val, 2)
        by_category[mat.category] = round(by_category.get(mat.category, 0.0) + val, 2)
    return {
        "total_valuation_usd": round(total_value, 2),
        "by_warehouse": by_warehouse,
        "by_category": by_category,
    }


@router.get("/suppliers/scorecards")
def get_supplier_scorecards(db: Session = Depends(get_db), _current_user: User = Depends(get_current_user)):
    """Compute supplier procurement spend, order fulfillment, and reliability tier scorecards."""
    suppliers = db.query(Supplier).order_by(Supplier.reliability_score.desc()).all()
    pos = db.query(PurchaseOrder).all()
    items = []
    for sup in suppliers:
        sup_pos = [p for p in pos if p.supplier_id == sup.id and p.status != "cancelled"]
        received_pos = [p for p in sup_pos if p.status == "received"]
        on_time = sum(
            1
            for p in received_pos
            if p.received_at and p.received_at <= p.expected_delivery
        )
        total_spend = round(sum(p.total_amount for p in sup_pos), 2)
        tier = "preferred" if sup.reliability_score >= 95.0 else ("approved" if sup.reliability_score >= 88.0 else "watch")
        items.append(
            {
                "supplier_id": sup.id,
                "code": sup.code,
                "name": sup.name,
                "lead_time_days": sup.lead_time_days,
                "reliability_score": sup.reliability_score,
                "tier": tier,
                "total_orders": len(sup_pos),
                "received_orders": len(received_pos),
                "on_time_orders": on_time,
                "total_spend_usd": total_spend,
            }
        )
    return {"items": items}


@router.get("/alerts/low-stock")
def get_low_stock_replenishment_alerts(db: Session = Depends(get_db), _current_user: User = Depends(get_current_user)):
    """Return low-stock inventory items ranked by deficit ratio and estimated replenishment cost."""
    items = (
        db.query(InventoryItem)
        .options(joinedload(InventoryItem.raw_material), joinedload(InventoryItem.warehouse))
        .all()
    )
    alerts = []
    for item in items:
        mat = item.raw_material
        if not mat or item.quantity_on_hand > mat.reorder_point:
            continue
        deficit = max(0.0, mat.reorder_point - item.quantity_on_hand)
        recommended_qty = round(max(deficit + mat.safety_stock, mat.reorder_point), 2)
        alerts.append(
            {
                "inventory_item_id": item.id,
                "warehouse_name": item.warehouse.name if item.warehouse else f"#{item.warehouse_id}",
                "material_sku": mat.sku,
                "material_name": mat.name,
                "quantity_on_hand": item.quantity_on_hand,
                "reorder_point": mat.reorder_point,
                "safety_stock": mat.safety_stock,
                "severity": "critical" if item.quantity_on_hand <= mat.safety_stock else "warning",
                "recommended_order_qty": recommended_qty,
                "estimated_cost_usd": round(recommended_qty * mat.unit_cost, 2),
            }
        )
    alerts.sort(key=lambda a: (0 if a["severity"] == "critical" else 1, -a["estimated_cost_usd"]))
    return {"alert_count": len(alerts), "total_estimated_cost_usd": round(sum(a["estimated_cost_usd"] for a in alerts), 2), "items": alerts}


@router.get("/warehouses/summary")
def get_warehouses_summary(db: Session = Depends(get_db), _current_user: User = Depends(get_current_user)):
    """Compute SKU counts, on-hand quantity, low-stock counts, and valuation per warehouse."""
    warehouses = db.query(Warehouse).order_by(Warehouse.id.asc()).all()
    items = db.query(InventoryItem).options(joinedload(InventoryItem.raw_material)).all()

    summary = []
    for wh in warehouses:
        wh_items = [i for i in items if i.warehouse_id == wh.id]
        valuation = sum(i.quantity_on_hand * (i.raw_material.unit_cost if i.raw_material else 0.0) for i in wh_items)
        low_count = sum(1 for i in wh_items if i.raw_material and i.quantity_on_hand <= i.raw_material.reorder_point)
        summary.append(
            {
                "warehouse_id": wh.id,
                "code": wh.code,
                "name": wh.name,
                "factory_id": wh.factory_id,
                "capacity_sqm": wh.capacity_sqm,
                "sku_count": len(wh_items),
                "total_units_on_hand": round(sum(i.quantity_on_hand for i in wh_items), 2),
                "low_stock_skus": low_count,
                "valuation_usd": round(valuation, 2),
            }
        )
    return {"items": summary}


@router.get("/transfers", response_model=List[StockTransferOut])
def list_stock_transfers(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = db.query(StockTransfer)
    if status_filter:
        query = query.filter(StockTransfer.status == status_filter)
    return query.order_by(StockTransfer.id.desc()).all()


@router.post("/transfers", response_model=StockTransferOut, status_code=status.HTTP_201_CREATED)
def create_stock_transfer(
    payload: StockTransferCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("inventory:write")),
):
    if payload.source_warehouse_id == payload.destination_warehouse_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Source and destination warehouses must differ")
    if not db.query(Warehouse).filter(Warehouse.id == payload.source_warehouse_id).first():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source warehouse not found")
    if not db.query(Warehouse).filter(Warehouse.id == payload.destination_warehouse_id).first():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Destination warehouse not found")
    if not db.query(RawMaterial).filter(RawMaterial.id == payload.raw_material_id).first():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Raw material not found")

    src_item = (
        db.query(InventoryItem)
        .filter(
            InventoryItem.warehouse_id == payload.source_warehouse_id,
            InventoryItem.raw_material_id == payload.raw_material_id,
        )
        .first()
    )
    if not src_item or src_item.quantity_on_hand < payload.quantity:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Insufficient source warehouse stock")

    tr_num = f"TRF-{datetime.now(timezone.utc).strftime('%y%m%d')}-{uuid.uuid4().hex[:5].upper()}"
    transfer = StockTransfer(
        transfer_number=tr_num,
        source_warehouse_id=payload.source_warehouse_id,
        destination_warehouse_id=payload.destination_warehouse_id,
        raw_material_id=payload.raw_material_id,
        quantity=payload.quantity,
        status="pending",
        requested_by=current_user.username,
        notes=payload.notes,
    )
    db.add(transfer)
    log_audit(
        db,
        action="stock_transfer_created",
        entity_type="stock_transfer",
        user_id=current_user.id,
        username=current_user.username,
        details={"transfer_number": tr_num, "qty": payload.quantity},
    )
    db.commit()
    db.refresh(transfer)
    return transfer


@router.post("/transfers/{transfer_id}/complete", response_model=StockTransferOut)
def complete_stock_transfer(
    transfer_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("inventory:write")),
):
    transfer = db.query(StockTransfer).filter(StockTransfer.id == transfer_id).first()
    if not transfer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transfer not found")
    if transfer.status == "completed":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Transfer already completed")

    src_item = (
        db.query(InventoryItem)
        .filter(
            InventoryItem.warehouse_id == transfer.source_warehouse_id,
            InventoryItem.raw_material_id == transfer.raw_material_id,
        )
        .first()
    )
    if not src_item or src_item.quantity_on_hand < transfer.quantity:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Insufficient source stock to complete transfer")

    dest_item = (
        db.query(InventoryItem)
        .filter(
            InventoryItem.warehouse_id == transfer.destination_warehouse_id,
            InventoryItem.raw_material_id == transfer.raw_material_id,
        )
        .first()
    )
    if not dest_item:
        dest_item = InventoryItem(
            warehouse_id=transfer.destination_warehouse_id,
            raw_material_id=transfer.raw_material_id,
            quantity_on_hand=0.0,
        )
        db.add(dest_item)
        db.flush()

    src_item.quantity_on_hand -= transfer.quantity
    dest_item.quantity_on_hand += transfer.quantity

    db.add(
        StockMovement(
            inventory_item_id=src_item.id,
            movement_type="outbound",
            quantity=transfer.quantity,
            reference_number=transfer.transfer_number,
            notes=f"Transfer out to WH#{transfer.destination_warehouse_id}",
            performed_by=current_user.username,
        )
    )
    db.add(
        StockMovement(
            inventory_item_id=dest_item.id,
            movement_type="inbound",
            quantity=transfer.quantity,
            reference_number=transfer.transfer_number,
            notes=f"Transfer in from WH#{transfer.source_warehouse_id}",
            performed_by=current_user.username,
        )
    )

    transfer.status = "completed"
    transfer.completed_at = datetime.now(timezone.utc)
    log_audit(
        db,
        action="stock_transfer_completed",
        entity_type="stock_transfer",
        entity_id=transfer.id,
        user_id=current_user.id,
        username=current_user.username,
        details={"transfer_number": transfer.transfer_number},
    )
    db.commit()
    db.refresh(transfer)
    return transfer


@router.get("/quotes", response_model=List[SupplierQuoteOut])
def list_supplier_quotes(
    raw_material_id: Optional[int] = None,
    supplier_id: Optional[int] = None,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = db.query(SupplierQuote)
    if raw_material_id is not None:
        query = query.filter(SupplierQuote.raw_material_id == raw_material_id)
    if supplier_id is not None:
        query = query.filter(SupplierQuote.supplier_id == supplier_id)
    return query.order_by(SupplierQuote.unit_price_usd.asc()).all()


@router.post("/quotes", response_model=SupplierQuoteOut, status_code=status.HTTP_201_CREATED)
def create_supplier_quote(
    payload: SupplierQuoteCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("inventory:write")),
):
    if not db.query(Supplier).filter(Supplier.id == payload.supplier_id).first():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Supplier not found")
    if not db.query(RawMaterial).filter(RawMaterial.id == payload.raw_material_id).first():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Raw material not found")

    code = payload.quote_code or f"RFQ-{datetime.now(timezone.utc).strftime('%y%m')}-{uuid.uuid4().hex[:5].upper()}"
    if db.query(SupplierQuote).filter(SupplierQuote.quote_code == code).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Quote code already exists")

    quote = SupplierQuote(
        quote_code=code,
        supplier_id=payload.supplier_id,
        raw_material_id=payload.raw_material_id,
        unit_price_usd=payload.unit_price_usd,
        lead_time_days=payload.lead_time_days,
        min_order_qty=payload.min_order_qty,
        valid_until=payload.valid_until,
        notes=payload.notes,
    )
    db.add(quote)
    log_audit(
        db,
        action="supplier_quote_created",
        entity_type="supplier_quote",
        user_id=current_user.id,
        username=current_user.username,
        details={"quote_code": code, "unit_price_usd": payload.unit_price_usd},
    )
    db.commit()
    db.refresh(quote)
    return quote


@router.get("/quotes/compare/{raw_material_id}")
def compare_vendor_quotes(
    raw_material_id: int,
    order_qty: float = Query(default=100.0, gt=0.0),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Rank active supplier RFQ quotes by total landed order cost and supplier reliability."""
    mat = db.query(RawMaterial).filter(RawMaterial.id == raw_material_id).first()
    if not mat:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Raw material not found")
    quotes = (
        db.query(SupplierQuote)
        .options(joinedload(SupplierQuote.supplier))
        .filter(SupplierQuote.raw_material_id == raw_material_id, SupplierQuote.status == "active")
        .all()
    )
    ranked = []
    for q in quotes:
        billable_qty = max(order_qty, q.min_order_qty)
        total_cost = round(billable_qty * q.unit_price_usd, 2)
        reliability = q.supplier.reliability_score if q.supplier else 90.0
        # Weighted score: lower price + faster lead time + higher reliability
        value_score = round((reliability * 1.2) - (q.unit_price_usd * 0.5) - (q.lead_time_days * 0.8), 2)
        ranked.append(
            {
                "quote_id": q.id,
                "quote_code": q.quote_code,
                "supplier_id": q.supplier_id,
                "supplier_name": q.supplier.name if q.supplier else f"#{q.supplier_id}",
                "supplier_reliability": reliability,
                "unit_price_usd": q.unit_price_usd,
                "lead_time_days": q.lead_time_days,
                "min_order_qty": q.min_order_qty,
                "total_cost_for_qty_usd": total_cost,
                "value_score": value_score,
            }
        )
    ranked.sort(key=lambda r: (r["total_cost_for_qty_usd"], -r["supplier_reliability"]))
    return {"raw_material_id": raw_material_id, "material_name": mat.name, "order_qty": order_qty, "quotes": ranked}
