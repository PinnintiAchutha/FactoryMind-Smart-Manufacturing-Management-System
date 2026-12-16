"""Multi-Factory and Department management APIs."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, require_permissions
from app.models.auth import User
from app.models.inventory import Warehouse
from app.models.machines import Machine
from app.models.organization import Department, Employee, Factory
from app.models.production import ProductionOrder
from app.schemas.organizations import (
    DepartmentCreate,
    DepartmentOut,
    DepartmentUpdate,
    FactoryCreate,
    FactoryOut,
    FactoryUpdate,
)
from app.services.audit_service import log_audit

router = APIRouter(prefix="/organizations", tags=["Factories & Departments"])


@router.get("/factories", response_model=List[FactoryOut])
def list_factories(
    active_only: bool = False,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = db.query(Factory)
    if active_only:
        query = query.filter(Factory.is_active.is_(True))
    return query.order_by(Factory.id.asc()).all()


@router.post("/factories", response_model=FactoryOut, status_code=status.HTTP_201_CREATED)
def create_factory(
    payload: FactoryCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("organizations:write")),
):
    if db.query(Factory).filter(Factory.code == payload.code).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Factory code already exists")
    factory = Factory(**payload.model_dump())
    db.add(factory)
    db.flush()
    log_audit(
        db,
        action="factory_created",
        entity_type="factory",
        entity_id=factory.id,
        user_id=current_user.id,
        username=current_user.username,
        details={"code": factory.code, "name": factory.name},
    )
    db.commit()
    db.refresh(factory)
    return factory


@router.patch("/factories/{factory_id}", response_model=FactoryOut)
def update_factory(
    factory_id: int,
    payload: FactoryUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("organizations:write")),
):
    factory = db.query(Factory).filter(Factory.id == factory_id).first()
    if not factory:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Factory not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(factory, k, v)
    log_audit(
        db,
        action="factory_updated",
        entity_type="factory",
        entity_id=factory.id,
        user_id=current_user.id,
        username=current_user.username,
    )
    db.commit()
    db.refresh(factory)
    return factory


@router.get("/departments", response_model=List[DepartmentOut])
def list_departments(
    factory_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = db.query(Department)
    if factory_id:
        query = query.filter(Department.factory_id == factory_id)
    return query.order_by(Department.id.asc()).all()


@router.post("/departments", response_model=DepartmentOut, status_code=status.HTTP_201_CREATED)
def create_department(
    payload: DepartmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("organizations:write")),
):
    if not db.query(Factory).filter(Factory.id == payload.factory_id).first():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Factory not found")
    dept = Department(**payload.model_dump())
    db.add(dept)
    db.flush()
    log_audit(
        db,
        action="department_created",
        entity_type="department",
        entity_id=dept.id,
        user_id=current_user.id,
        username=current_user.username,
        details={"code": dept.code},
    )
    db.commit()
    db.refresh(dept)
    return dept


@router.get("/factories/{factory_id}/summary")
def get_factory_summary(
    factory_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Return operational overview for a single manufacturing plant."""
    factory = db.query(Factory).filter(Factory.id == factory_id).first()
    if not factory:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Factory not found")
    depts = db.query(Department).filter(Department.factory_id == factory_id).all()
    dept_ids = [d.id for d in depts]
    employees = db.query(Employee).filter(Employee.department_id.in_(dept_ids)).count() if dept_ids else 0
    machines = db.query(Machine).filter(Machine.factory_id == factory_id).all()
    warehouses = db.query(Warehouse).filter(Warehouse.factory_id == factory_id).count()
    active_orders = (
        db.query(ProductionOrder)
        .filter(ProductionOrder.factory_id == factory_id, ProductionOrder.status.in_(["planned", "scheduled", "in_progress"]))
        .count()
    )
    return {
        "factory_id": factory.id,
        "code": factory.code,
        "name": factory.name,
        "location": factory.location,
        "daily_capacity_units": factory.daily_capacity_units,
        "department_count": len(depts),
        "employee_count": employees,
        "machine_count": len(machines),
        "avg_machine_health": round(sum(m.health_score for m in machines) / len(machines), 2) if machines else 100.0,
        "warehouse_count": warehouses,
        "active_production_orders": active_orders,
    }


@router.patch("/departments/{dept_id}", response_model=DepartmentOut)
def update_department(
    dept_id: int,
    payload: DepartmentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("organizations:write")),
):
    dept = db.query(Department).filter(Department.id == dept_id).first()
    if not dept:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(dept, k, v)
    db.commit()
    db.refresh(dept)
    return dept


@router.get("/factories/{factory_id}/summary")
def get_factory_summary(
    factory_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Return operational overview for a single manufacturing plant."""
    factory = db.query(Factory).filter(Factory.id == factory_id).first()
    if not factory:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Factory not found")
    depts = db.query(Department).filter(Department.factory_id == factory_id).all()
    dept_ids = [d.id for d in depts]
    employees = db.query(Employee).filter(Employee.department_id.in_(dept_ids)).count() if dept_ids else 0
    machines = db.query(Machine).filter(Machine.factory_id == factory_id).all()
    warehouses = db.query(Warehouse).filter(Warehouse.factory_id == factory_id).count()
    active_orders = (
        db.query(ProductionOrder)
        .filter(ProductionOrder.factory_id == factory_id, ProductionOrder.status.in_(["planned", "scheduled", "in_progress"]))
        .count()
    )
    return {
        "factory_id": factory.id,
        "code": factory.code,
        "name": factory.name,
        "location": factory.location,
        "daily_capacity_units": factory.daily_capacity_units,
        "department_count": len(depts),
        "employee_count": employees,
        "machine_count": len(machines),
        "avg_machine_health": round(sum(m.health_score for m in machines) / len(machines), 2) if machines else 100.0,
        "warehouse_count": warehouses,
        "active_production_orders": active_orders,
    }


@router.get("/departments/{dept_id}/summary")
def get_department_summary(
    dept_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Return staffing, equipment health, and productivity efficiency overview for a department."""
    dept = db.query(Department).filter(Department.id == dept_id).first()
    if not dept:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found")

    emps = db.query(Employee).filter(Employee.department_id == dept_id).all()
    machines = db.query(Machine).filter(Machine.department_id == dept_id).all()
    avg_prod = round(sum(e.productivity_score for e in emps) / len(emps), 2) if emps else 0.0
    avg_health = round(sum(m.health_score for m in machines) / len(machines), 2) if machines else 100.0
    return {
        "department_id": dept.id,
        "factory_id": dept.factory_id,
        "code": dept.code,
        "name": dept.name,
        "head_name": dept.head_name,
        "target_efficiency_pct": dept.target_efficiency_pct,
        "employee_count": len(emps),
        "avg_productivity_score": avg_prod,
        "machine_count": len(machines),
        "avg_machine_health": avg_health,
    }
