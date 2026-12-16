"""Bill of Materials (BOM) and Material Requirements Planning (MRP) APIs."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.security import get_current_user, require_permissions
from app.models.auth import User
from app.models.inventory import RawMaterial, Warehouse
from app.models.mrp import BOMItem, BillOfMaterials, MRPRecommendation, MRPRun
from app.models.production import Product
from app.schemas.mrp import (
    BOMCreate,
    BOMItemOut,
    BOMOut,
    BOMUpdate,
    ConvertMRPToPORequest,
    MRPRecommendationOut,
    MRPRunOut,
    MRPRunRequest,
)
from app.services.audit_service import log_audit
from app.services.mrp_service import compute_bom_unit_cost, convert_recommendation_to_po, execute_mrp_explosion

router = APIRouter(prefix="/mrp", tags=["BOM & Material Requirements Planning"])


def _serialize_bom(bom: BillOfMaterials) -> BOMOut:
    return BOMOut(
        id=bom.id,
        product_id=bom.product_id,
        product_sku=bom.product.sku if bom.product else None,
        product_name=bom.product.name if bom.product else None,
        version=bom.version,
        is_active=bom.is_active,
        yield_pct=bom.yield_pct,
        notes=bom.notes,
        created_at=bom.created_at,
        items=[
            BOMItemOut(
                id=i.id,
                raw_material_id=i.raw_material_id,
                quantity_per_unit=i.quantity_per_unit,
                scrap_allowance_pct=i.scrap_allowance_pct,
                unit=i.unit,
                material_sku=i.raw_material.sku if i.raw_material else None,
                material_name=i.raw_material.name if i.raw_material else None,
                unit_cost=i.raw_material.unit_cost if i.raw_material else None,
            )
            for i in bom.items
        ],
    )


def _serialize_mrp_run(run: MRPRun) -> MRPRunOut:
    return MRPRunOut(
        id=run.id,
        run_code=run.run_code,
        factory_id=run.factory_id,
        horizon_days=run.horizon_days,
        status=run.status,
        orders_analyzed=run.orders_analyzed,
        total_shortages=run.total_shortages,
        estimated_procurement_cost=run.estimated_procurement_cost,
        created_by=run.created_by,
        created_at=run.created_at,
        recommendations=[
            MRPRecommendationOut(
                id=r.id,
                mrp_run_id=r.mrp_run_id,
                raw_material_id=r.raw_material_id,
                material_sku=r.raw_material.sku if r.raw_material else None,
                material_name=r.raw_material.name if r.raw_material else None,
                unit=r.raw_material.unit if r.raw_material else None,
                gross_requirement=r.gross_requirement,
                available_stock=r.available_stock,
                on_order_qty=r.on_order_qty,
                net_shortage=r.net_shortage,
                suggested_order_qty=r.suggested_order_qty,
                recommended_supplier_id=r.recommended_supplier_id,
                supplier_name=r.recommended_supplier.name if r.recommended_supplier else None,
                estimated_cost=r.estimated_cost,
                status=r.status,
                purchase_order_id=r.purchase_order_id,
            )
            for r in run.recommendations
        ],
    )


@router.get("/boms", response_model=List[BOMOut])
def list_boms(
    product_id: Optional[int] = None,
    active_only: bool = False,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = db.query(BillOfMaterials).options(
        joinedload(BillOfMaterials.product),
        joinedload(BillOfMaterials.items).joinedload(BOMItem.raw_material),
    )
    if product_id:
        query = query.filter(BillOfMaterials.product_id == product_id)
    if active_only:
        query = query.filter(BillOfMaterials.is_active.is_(True))
    return [_serialize_bom(b) for b in query.order_by(BillOfMaterials.id.asc()).all()]


@router.post("/boms", response_model=BOMOut, status_code=status.HTTP_201_CREATED)
def create_bom(
    payload: BOMCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("production:write")),
):
    if not db.query(Product).filter(Product.id == payload.product_id).first():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    dup = (
        db.query(BillOfMaterials)
        .filter(BillOfMaterials.product_id == payload.product_id, BillOfMaterials.version == payload.version)
        .first()
    )
    if dup:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="BOM version already exists for product")

    bom = BillOfMaterials(
        product_id=payload.product_id,
        version=payload.version,
        is_active=payload.is_active,
        yield_pct=payload.yield_pct,
        notes=payload.notes,
    )
    db.add(bom)
    db.flush()

    for line in payload.items:
        mat = db.query(RawMaterial).filter(RawMaterial.id == line.raw_material_id).first()
        if not mat:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Raw material #{line.raw_material_id} not found")
        db.add(
            BOMItem(
                bom_id=bom.id,
                raw_material_id=line.raw_material_id,
                quantity_per_unit=line.quantity_per_unit,
                scrap_allowance_pct=line.scrap_allowance_pct,
                unit=line.unit or mat.unit,
            )
        )

    log_audit(
        db,
        action="bom_created",
        entity_type="bill_of_materials",
        entity_id=bom.id,
        user_id=current_user.id,
        username=current_user.username,
        details={"product_id": payload.product_id, "version": payload.version, "items": len(payload.items)},
    )
    db.commit()
    bom = (
        db.query(BillOfMaterials)
        .options(joinedload(BillOfMaterials.product), joinedload(BillOfMaterials.items).joinedload(BOMItem.raw_material))
        .filter(BillOfMaterials.id == bom.id)
        .first()
    )
    return _serialize_bom(bom)


@router.patch("/boms/{bom_id}", response_model=BOMOut)
def update_bom(
    bom_id: int,
    payload: BOMUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("production:write")),
):
    bom = db.query(BillOfMaterials).filter(BillOfMaterials.id == bom_id).first()
    if not bom:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="BOM not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(bom, k, v)
    log_audit(db, action="bom_updated", entity_type="bill_of_materials", entity_id=bom.id, user_id=current_user.id, username=current_user.username)
    db.commit()
    bom = (
        db.query(BillOfMaterials)
        .options(joinedload(BillOfMaterials.product), joinedload(BillOfMaterials.items).joinedload(BOMItem.raw_material))
        .filter(BillOfMaterials.id == bom.id)
        .first()
    )
    return _serialize_bom(bom)


@router.get("/boms/{bom_id}/costing")
def get_bom_costing(bom_id: int, db: Session = Depends(get_db), _current_user: User = Depends(get_current_user)):
    bom = (
        db.query(BillOfMaterials)
        .options(joinedload(BillOfMaterials.product), joinedload(BillOfMaterials.items).joinedload(BOMItem.raw_material))
        .filter(BillOfMaterials.id == bom_id)
        .first()
    )
    if not bom:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="BOM not found")
    unit_material_cost = compute_bom_unit_cost(bom)
    selling_price = bom.product.unit_price if bom.product else 0.0
    gross_margin_pct = round(((selling_price - unit_material_cost) / selling_price) * 100.0, 2) if selling_price > 0 else 0.0
    return {
        "bom_id": bom.id,
        "product_name": bom.product.name if bom.product else None,
        "unit_material_cost": unit_material_cost,
        "selling_price": selling_price,
        "material_gross_margin_pct": gross_margin_pct,
    }


@router.post("/boms/{bom_id}/activate", response_model=BOMOut)
def activate_bom_version(
    bom_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("production:write")),
):
    """Activate a BOM revision and deactivate sibling versions for the same product."""
    bom = (
        db.query(BillOfMaterials)
        .options(joinedload(BillOfMaterials.product), joinedload(BillOfMaterials.items).joinedload(BOMItem.raw_material))
        .filter(BillOfMaterials.id == bom_id)
        .first()
    )
    if not bom:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="BOM not found")

    db.query(BillOfMaterials).filter(BillOfMaterials.product_id == bom.product_id, BillOfMaterials.id != bom.id).update(
        {"is_active": False}, synchronize_session=False
    )
    bom.is_active = True
    log_audit(
        db,
        action="bom_activated",
        entity_type="bill_of_materials",
        entity_id=bom.id,
        user_id=current_user.id,
        username=current_user.username,
        details={"product_id": bom.product_id, "version": bom.version},
    )
    db.commit()
    db.refresh(bom)
    return _serialize_bom(bom)


@router.get("/runs", response_model=List[MRPRunOut])
def list_mrp_runs(
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    runs = (
        db.query(MRPRun)
        .options(
            joinedload(MRPRun.recommendations).joinedload(MRPRecommendation.raw_material),
            joinedload(MRPRun.recommendations).joinedload(MRPRecommendation.recommended_supplier),
        )
        .order_by(MRPRun.created_at.desc())
        .limit(limit)
        .all()
    )
    return [_serialize_mrp_run(r) for r in runs]


@router.get("/runs/{run_id}", response_model=MRPRunOut)
def get_mrp_run(run_id: int, db: Session = Depends(get_db), _current_user: User = Depends(get_current_user)):
    """Fetch a single MRP run with its full material recommendations."""
    run = (
        db.query(MRPRun)
        .options(
            joinedload(MRPRun.recommendations).joinedload(MRPRecommendation.raw_material),
            joinedload(MRPRun.recommendations).joinedload(MRPRecommendation.recommended_supplier),
        )
        .filter(MRPRun.id == run_id)
        .first()
    )
    if not run:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="MRP run not found")
    return _serialize_mrp_run(run)


@router.post("/runs", response_model=MRPRunOut, status_code=status.HTTP_201_CREATED)
def trigger_mrp_run(
    payload: MRPRunRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("production:write")),
):
    run = execute_mrp_explosion(
        db,
        factory_id=payload.factory_id,
        horizon_days=payload.horizon_days,
        created_by=current_user.username,
    )
    log_audit(
        db,
        action="mrp_run_executed",
        entity_type="mrp_run",
        entity_id=run.id,
        user_id=current_user.id,
        username=current_user.username,
        details={"run_code": run.run_code, "total_shortages": run.total_shortages},
    )
    db.commit()
    run = (
        db.query(MRPRun)
        .options(
            joinedload(MRPRun.recommendations).joinedload(MRPRecommendation.raw_material),
            joinedload(MRPRun.recommendations).joinedload(MRPRecommendation.recommended_supplier),
        )
        .filter(MRPRun.id == run.id)
        .first()
    )
    return _serialize_mrp_run(run)


@router.post("/recommendations/{rec_id}/convert-po")
def convert_mrp_to_po(
    rec_id: int,
    payload: ConvertMRPToPORequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("inventory:write")),
):
    rec = (
        db.query(MRPRecommendation)
        .options(joinedload(MRPRecommendation.raw_material))
        .filter(MRPRecommendation.id == rec_id)
        .first()
    )
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="MRP recommendation not found")
    if not db.query(Warehouse).filter(Warehouse.id == payload.warehouse_id).first():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Warehouse not found")
    try:
        po = convert_recommendation_to_po(
            db,
            rec,
            warehouse_id=payload.warehouse_id,
            supplier_id=payload.supplier_id,
            notes=payload.notes,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    log_audit(
        db,
        action="mrp_converted_to_po",
        entity_type="purchase_order",
        entity_id=po.id,
        user_id=current_user.id,
        username=current_user.username,
        details={"po_number": po.po_number, "mrp_recommendation_id": rec.id},
    )
    db.commit()
    return {"purchase_order_id": po.id, "po_number": po.po_number, "total_amount": po.total_amount, "status": po.status}
