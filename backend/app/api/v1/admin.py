"""Administration & Security APIs: Users, Roles, Permissions, Audit Logs, Configs, Backups."""

import csv
import io
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.security import get_current_user, hash_password, require_permissions
from app.models.auth import AuditLog, Permission, Role, SystemConfig, User
from app.schemas.auth import (
    AuditLogOut,
    PermissionOut,
    RoleOut,
    RoleUpdatePermissions,
    SystemConfigOut,
    SystemConfigUpdate,
    UserCreate,
    UserOut,
    UserUpdate,
)
from app.schemas.common import PaginatedResponse, StatusMessage
from app.api.v1.auth import _serialize_user
from app.services.audit_service import log_audit
from app.services.backup_service import create_json_backup, list_backups, restore_json_backup

router = APIRouter(prefix="/admin", tags=["Administration & Security"])


@router.get("/users", response_model=PaginatedResponse[UserOut])
def list_users(
    search: Optional[str] = None,
    role_id: Optional[int] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_permissions("admin:read")),
):
    query = db.query(User).options(joinedload(User.role).joinedload(Role.permissions))
    if search:
        like = f"%{search}%"
        query = query.filter((User.username.ilike(like)) | (User.full_name.ilike(like)) | (User.email.ilike(like)))
    if role_id:
        query = query.filter(User.role_id == role_id)
    total = query.count()
    users = query.order_by(User.id.asc()).offset((page - 1) * page_size).limit(page_size).all()
    total_pages = max(1, (total + page_size - 1) // page_size)
    return PaginatedResponse(
        items=[_serialize_user(u) for u in users],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/users/{user_id}", response_model=UserOut)
def get_user_detail(
    user_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_permissions("admin:read")),
):
    """Fetch full account details and resolved RBAC permissions for a single user."""
    user = (
        db.query(User)
        .options(joinedload(User.role).joinedload(Role.permissions))
        .filter(User.id == user_id)
        .first()
    )
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return _serialize_user(user)


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("admin:write")),
):
    if db.query(User).filter((User.username == payload.username) | (User.email == payload.email)).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username or email already exists")
    role = db.query(Role).filter(Role.id == payload.role_id).first()
    if not role:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found")

    user = User(
        username=payload.username,
        email=payload.email,
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        role_id=payload.role_id,
        factory_id=payload.factory_id,
        is_active=payload.is_active,
    )
    db.add(user)
    db.flush()
    log_audit(
        db,
        action="user_created",
        entity_type="user",
        entity_id=user.id,
        user_id=current_user.id,
        username=current_user.username,
        details={"created_username": user.username, "role": role.name},
    )
    db.commit()
    user = (
        db.query(User)
        .options(joinedload(User.role).joinedload(Role.permissions))
        .filter(User.id == user.id)
        .first()
    )
    return _serialize_user(user)


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    payload: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("admin:write")),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    data = payload.model_dump(exclude_unset=True)
    if "password" in data and data["password"]:
        user.hashed_password = hash_password(data.pop("password"))
    for k, v in data.items():
        setattr(user, k, v)
    log_audit(
        db,
        action="user_updated",
        entity_type="user",
        entity_id=user.id,
        user_id=current_user.id,
        username=current_user.username,
        details={"updated_fields": list(data.keys())},
    )
    db.commit()
    user = (
        db.query(User)
        .options(joinedload(User.role).joinedload(Role.permissions))
        .filter(User.id == user.id)
        .first()
    )
    return _serialize_user(user)


@router.get("/roles", response_model=List[RoleOut])
def list_roles(
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_permissions("admin:read")),
):
    return db.query(Role).options(joinedload(Role.permissions)).order_by(Role.id.asc()).all()


@router.get("/permissions", response_model=List[PermissionOut])
def list_permissions(
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_permissions("admin:read")),
):
    return db.query(Permission).order_by(Permission.module.asc(), Permission.code.asc()).all()


@router.put("/roles/{role_id}/permissions", response_model=RoleOut)
def update_role_permissions(
    role_id: int,
    payload: RoleUpdatePermissions,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("admin:write")),
):
    role = db.query(Role).options(joinedload(Role.permissions)).filter(Role.id == role_id).first()
    if not role:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found")
    perms = db.query(Permission).filter(Permission.code.in_(payload.permission_codes)).all()
    role.permissions = perms
    log_audit(
        db,
        action="role_permissions_updated",
        entity_type="role",
        entity_id=role.id,
        user_id=current_user.id,
        username=current_user.username,
        details={"role": role.name, "permission_count": len(perms)},
    )
    db.commit()
    db.refresh(role)
    return role


@router.get("/audit-logs", response_model=PaginatedResponse[AuditLogOut])
def list_audit_logs(
    action: Optional[str] = None,
    entity_type: Optional[str] = None,
    username: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_permissions("admin:read")),
):
    query = db.query(AuditLog)
    if action:
        query = query.filter(AuditLog.action.ilike(f"%{action}%"))
    if entity_type:
        query = query.filter(AuditLog.entity_type == entity_type)
    if username:
        query = query.filter(AuditLog.username.ilike(f"%{username}%"))
    total = query.count()
    items = query.order_by(AuditLog.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, (total + page_size - 1) // page_size),
    )


@router.get("/configs", response_model=List[SystemConfigOut])
def list_configs(
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_permissions("admin:read")),
):
    return db.query(SystemConfig).order_by(SystemConfig.category.asc(), SystemConfig.key.asc()).all()


@router.put("/configs/{config_key}", response_model=SystemConfigOut)
def update_config(
    config_key: str,
    payload: SystemConfigUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("admin:write")),
):
    cfg = db.query(SystemConfig).filter(SystemConfig.key == config_key).first()
    if not cfg:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Config key not found")
    if not cfg.is_editable:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Configuration key is read-only")
    cfg.value = payload.value
    if payload.description is not None:
        cfg.description = payload.description
    log_audit(
        db,
        action="system_config_updated",
        entity_type="system_config",
        entity_id=cfg.key,
        user_id=current_user.id,
        username=current_user.username,
        details={"value": cfg.value},
    )
    db.commit()
    db.refresh(cfg)
    return cfg


@router.get("/backups")
def get_backups(_current_user: User = Depends(require_permissions("admin:read"))):
    return {"items": list_backups()}


@router.post("/backups", status_code=status.HTTP_201_CREATED)
def trigger_backup(
    label: str = "manual",
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("admin:write")),
):
    result = create_json_backup(db, label=label)
    log_audit(
        db,
        action="database_backup_created",
        entity_type="system",
        entity_id=result["filename"],
        user_id=current_user.id,
        username=current_user.username,
        details=result,
    )
    db.commit()
    return result


@router.post("/backups/{filename}/restore", response_model=dict)
def trigger_restore(
    filename: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("admin:write")),
):
    try:
        result = restore_json_backup(db, filename)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    log_audit(
        db,
        action="database_backup_restored",
        entity_type="system",
        entity_id=filename,
        user_id=current_user.id,
        username=current_user.username,
        details=result,
    )
    db.commit()
    return result


@router.get("/activity/summary")
def activity_summary(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Return high-level user & security activity summary."""
    total_users = db.query(User).count()
    active_users = db.query(User).filter(User.is_active.is_(True)).count()
    recent_events = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(10).all()
    return {
        "total_users": total_users,
        "active_users": active_users,
        "recent_events": [AuditLogOut.model_validate(e) for e in recent_events],
    }


@router.get("/database/stats")
def database_table_stats(
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_permissions("admin:read")),
):
    """Return live row counts across all ORM tables and active database dialect metadata."""
    from sqlalchemy import func, select
    from app.core.database import Base

    table_counts = {}
    for table_name, table in sorted(Base.metadata.tables.items()):
        count = db.execute(select(func.count()).select_from(table)).scalar_one()
        table_counts[table_name] = int(count)
    return {
        "dialect": db.bind.dialect.name if db.bind else "unknown",
        "table_count": len(table_counts),
        "total_rows": sum(table_counts.values()),
        "tables": table_counts,
    }


@router.get("/audit-logs/summary")
def audit_logs_summary(
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_permissions("admin:read")),
):
    """Aggregate audit trail volume by action, entity type, and actor username."""
    logs = db.query(AuditLog).all()
    by_action: dict[str, int] = {}
    by_entity: dict[str, int] = {}
    by_actor: dict[str, int] = {}
    for entry in logs:
        by_action[entry.action] = by_action.get(entry.action, 0) + 1
        by_entity[entry.entity_type] = by_entity.get(entry.entity_type, 0) + 1
        by_actor[entry.username] = by_actor.get(entry.username, 0) + 1

    return {
        "total_events": len(logs),
        "top_actions": sorted(by_action.items(), key=lambda x: -x[1])[:10],
        "by_entity_type": by_entity,
        "by_actor": by_actor,
    }


@router.get("/audit-logs/export/csv")
def export_audit_logs_csv(
    action: Optional[str] = None,
    entity_type: Optional[str] = None,
    username: Optional[str] = None,
    limit: int = Query(500, ge=1, le=5000),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_permissions("admin:read")),
):
    """Export filtered audit logs as a downloadable CSV compliance report."""
    query = db.query(AuditLog)
    if action:
        query = query.filter(AuditLog.action.ilike(f"%{action}%"))
    if entity_type:
        query = query.filter(AuditLog.entity_type == entity_type)
    if username:
        query = query.filter(AuditLog.username.ilike(f"%{username}%"))
    rows = query.order_by(AuditLog.created_at.desc()).limit(limit).all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["id", "created_at", "username", "action", "entity_type", "entity_id", "ip_address"])
    for r in rows:
        writer.writerow([r.id, r.created_at.isoformat(), r.username, r.action, r.entity_type, r.entity_id or "", r.ip_address or ""])

    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="factorymind_audit_logs.csv"'},
    )
