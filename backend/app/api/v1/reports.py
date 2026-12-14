"""Reports & Analytics APIs with JSON preview, CSV download, and PDF export."""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.auth import User
from app.services.report_service import build_report_table, generate_csv_bytes, generate_pdf_bytes

router = APIRouter(prefix="/reports", tags=["Reports & Analytics"])

SUPPORTED_TYPES = {"production", "machines", "inventory", "quality", "workforce", "maintenance"}


@router.get("")
def list_report_catalog(_current_user: User = Depends(get_current_user)):
    """Return catalog of available enterprise manufacturing reports and export formats."""
    return {
        "formats": ["json", "csv", "pdf"],
        "filters": ["start_date", "end_date", "factory_id"],
        "reports": [
            {"id": rtype, "preview_url": f"/api/v1/reports/{rtype}", "csv_url": f"/api/v1/reports/{rtype}/export/csv", "pdf_url": f"/api/v1/reports/{rtype}/export/pdf"}
            for rtype in sorted(SUPPORTED_TYPES)
        ],
    }


@router.get("/{report_type}")
def preview_report(
    report_type: str,
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    factory_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    if report_type not in SUPPORTED_TYPES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid report type. Allowed: {sorted(SUPPORTED_TYPES)}")
    title, headers, rows = build_report_table(db, report_type, start_date, end_date, factory_id)
    return {"title": title, "headers": headers, "rows": rows, "row_count": len(rows)}


@router.get("/{report_type}/export/csv")
def export_report_csv(
    report_type: str,
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    factory_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    if report_type not in SUPPORTED_TYPES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid report type")
    _, headers, rows = build_report_table(db, report_type, start_date, end_date, factory_id)
    data = generate_csv_bytes(headers, rows)
    return Response(
        content=data,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=factorymind_{report_type}_report.csv"},
    )


@router.get("/{report_type}/export/pdf")
def export_report_pdf(
    report_type: str,
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    factory_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    if report_type not in SUPPORTED_TYPES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid report type")
    title, headers, rows = build_report_table(db, report_type, start_date, end_date, factory_id)
    pdf = generate_pdf_bytes(title, headers, rows)
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=factorymind_{report_type}_report.pdf"},
    )
