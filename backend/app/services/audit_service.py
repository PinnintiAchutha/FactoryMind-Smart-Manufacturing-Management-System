"""Audit trail service for recording security and domain events."""

import json
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.models.auth import AuditLog


def log_audit(
    db: Session,
    *,
    action: str,
    entity_type: str,
    entity_id: Optional[Any] = None,
    user_id: Optional[int] = None,
    username: str = "system",
    details: Optional[Dict[str, Any]] = None,
    ip_address: Optional[str] = None,
) -> AuditLog:
    """Persist an immutable audit log entry inside the current DB session."""
    safe_details = json.loads(json.dumps(details or {}, default=str))
    entry = AuditLog(
        user_id=user_id,
        username=username,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        details=safe_details,
        ip_address=ip_address,
    )
    db.add(entry)
    db.flush()
    return entry
