"""Notification & Alert Management APIs."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.auth import User
from app.models.intelligence import Notification, NotificationPreference
from app.schemas.common import StatusMessage
from app.schemas.customers import NotificationOut, NotificationPreferenceOut, NotificationPreferenceUpdate
from app.services.alert_service import evaluate_operational_alerts

router = APIRouter(prefix="/notifications", tags=["Notifications & Alerts"])


@router.get("", response_model=List[NotificationOut])
def list_notifications(
    category: Optional[str] = None,
    severity: Optional[str] = None,
    unread_only: bool = False,
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Notification).filter((Notification.user_id.is_(None)) | (Notification.user_id == current_user.id))
    if category:
        query = query.filter(Notification.category == category)
    if severity:
        query = query.filter(Notification.severity == severity)
    if unread_only:
        query = query.filter(Notification.is_read.is_(False))
    return query.order_by(Notification.created_at.desc()).limit(limit).all()


@router.post("/evaluate", response_model=List[NotificationOut])
def trigger_alert_scan(db: Session = Depends(get_db), _current_user: User = Depends(get_current_user)):
    """Scan live operational state for low stock, machine risk, delays, and approaching deadlines."""
    return evaluate_operational_alerts(db)


@router.patch("/{notif_id}/read", response_model=NotificationOut)
def mark_notification_read(
    notif_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    notif = db.query(Notification).filter(Notification.id == notif_id).first()
    if not notif:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
    notif.is_read = True
    db.commit()
    db.refresh(notif)
    return notif


@router.post("/mark-all-read", response_model=StatusMessage)
def mark_all_read(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    db.query(Notification).filter(
        ((Notification.user_id.is_(None)) | (Notification.user_id == current_user.id)),
        Notification.is_read.is_(False),
    ).update({"is_read": True}, synchronize_session=False)
    db.commit()
    return StatusMessage(message="All notifications marked as read")


@router.get("/preferences", response_model=NotificationPreferenceOut)
def get_preferences(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    pref = db.query(NotificationPreference).filter(NotificationPreference.user_id == current_user.id).first()
    if not pref:
        pref = NotificationPreference(user_id=current_user.id)
        db.add(pref)
        db.commit()
        db.refresh(pref)
    return pref


@router.put("/preferences", response_model=NotificationPreferenceOut)
def update_preferences(
    payload: NotificationPreferenceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    pref = db.query(NotificationPreference).filter(NotificationPreference.user_id == current_user.id).first()
    if not pref:
        pref = NotificationPreference(user_id=current_user.id)
        db.add(pref)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(pref, k, v)
    db.commit()
    db.refresh(pref)
    return pref


@router.get("/summary")
def notifications_summary(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Return unread and total notification counts grouped by category and severity."""
    items = (
        db.query(Notification)
        .filter((Notification.user_id.is_(None)) | (Notification.user_id == current_user.id))
        .all()
    )
    by_category: dict[str, int] = {}
    by_severity: dict[str, int] = {}
    unread = 0
    for n in items:
        if not n.is_read:
            unread += 1
        by_category[n.category] = by_category.get(n.category, 0) + 1
        by_severity[n.severity] = by_severity.get(n.severity, 0) + 1
    return {
        "total": len(items),
        "unread": unread,
        "by_category": by_category,
        "by_severity": by_severity,
    }


@router.delete("/{notif_id}", response_model=StatusMessage)
def delete_notification(
    notif_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Dismiss a notification belonging to the current user or broadcast channel."""
    notif = (
        db.query(Notification)
        .filter(Notification.id == notif_id, (Notification.user_id.is_(None)) | (Notification.user_id == current_user.id))
        .first()
    )
    if not notif:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
    db.delete(notif)
    db.commit()
    return StatusMessage(message=f"Notification #{notif_id} dismissed")
