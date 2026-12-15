"""Employee & Workforce Management APIs: Employees, Shifts, Attendance, Productivity."""

from datetime import date, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, require_permissions
from app.models.auth import User
from app.models.organization import (
    AttendanceRecord,
    Department,
    Employee,
    OperatorCertification,
    ShiftSchedule,
    TrainingSession,
)
from app.schemas.organizations import (
    AttendanceCreate,
    AttendanceOut,
    CertificationCreate,
    CertificationOut,
    EmployeeCreate,
    EmployeeOut,
    EmployeeUpdate,
    ShiftCreate,
    ShiftOut,
    TrainingSessionCreate,
    TrainingSessionOut,
)
from app.services.audit_service import log_audit

router = APIRouter(prefix="/workforce", tags=["Workforce Management"])


@router.get("/employees", response_model=List[EmployeeOut])
def list_employees(
    department_id: Optional[int] = None,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = db.query(Employee)
    if department_id:
        query = query.filter(Employee.department_id == department_id)
    if status_filter:
        query = query.filter(Employee.status == status_filter)
    if search:
        like = f"%{search}%"
        query = query.filter((Employee.full_name.ilike(like)) | (Employee.employee_code.ilike(like)))
    return query.order_by(Employee.id.asc()).all()


@router.post("/employees", response_model=EmployeeOut, status_code=status.HTTP_201_CREATED)
def create_employee(
    payload: EmployeeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("workforce:write")),
):
    if db.query(Employee).filter((Employee.employee_code == payload.employee_code) | (Employee.email == payload.email)).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Employee code or email already exists")
    if not db.query(Department).filter(Department.id == payload.department_id).first():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found")
    emp = Employee(**payload.model_dump())
    db.add(emp)
    log_audit(db, action="employee_created", entity_type="employee", user_id=current_user.id, username=current_user.username)
    db.commit()
    db.refresh(emp)
    return emp


@router.patch("/employees/{emp_id}", response_model=EmployeeOut)
def update_employee(
    emp_id: int,
    payload: EmployeeUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("workforce:write")),
):
    emp = db.query(Employee).filter(Employee.id == emp_id).first()
    if not emp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(emp, k, v)
    db.commit()
    db.refresh(emp)
    return emp


@router.get("/shifts", response_model=List[ShiftOut])
def list_shifts(
    employee_id: Optional[int] = None,
    shift_name: Optional[str] = None,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = db.query(ShiftSchedule)
    if employee_id:
        query = query.filter(ShiftSchedule.employee_id == employee_id)
    if shift_name:
        query = query.filter(ShiftSchedule.shift_name == shift_name)
    return query.order_by(ShiftSchedule.shift_date.desc()).all()


@router.post("/shifts", response_model=ShiftOut, status_code=status.HTTP_201_CREATED)
def create_shift(
    payload: ShiftCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("workforce:write")),
):
    if not db.query(Employee).filter(Employee.id == payload.employee_id).first():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found")
    shift = ShiftSchedule(**payload.model_dump())
    db.add(shift)
    log_audit(db, action="shift_assigned", entity_type="shift_schedule", user_id=current_user.id, username=current_user.username)
    db.commit()
    db.refresh(shift)
    return shift


@router.get("/attendance", response_model=List[AttendanceOut])
def list_attendance(
    employee_id: Optional[int] = None,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = db.query(AttendanceRecord)
    if employee_id:
        query = query.filter(AttendanceRecord.employee_id == employee_id)
    return query.order_by(AttendanceRecord.work_date.desc()).limit(200).all()


@router.post("/attendance", response_model=AttendanceOut, status_code=status.HTTP_201_CREATED)
def log_attendance(
    payload: AttendanceCreate,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_permissions("workforce:write")),
):
    existing = (
        db.query(AttendanceRecord)
        .filter(AttendanceRecord.employee_id == payload.employee_id, AttendanceRecord.work_date == payload.work_date)
        .first()
    )
    if existing:
        for k, v in payload.model_dump().items():
            setattr(existing, k, v)
        db.commit()
        db.refresh(existing)
        return existing
    record = AttendanceRecord(**payload.model_dump())
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@router.get("/analytics")
def workforce_analytics(db: Session = Depends(get_db), _current_user: User = Depends(get_current_user)):
    """Aggregate headcount, skill coverage, attendance rate, and productivity."""
    employees = db.query(Employee).all()
    attendance = db.query(AttendanceRecord).all()
    present_count = sum(1 for a in attendance if a.status in ("present", "late"))
    avg_productivity = round(sum(e.productivity_score for e in employees) / len(employees), 2) if employees else 0.0
    skill_counts = {}
    for e in employees:
        for s in e.skills or []:
            skill_counts[s] = skill_counts.get(s, 0) + 1
    return {
        "total_employees": len(employees),
        "active_employees": sum(1 for e in employees if e.status == "active"),
        "avg_productivity_score": avg_productivity,
        "attendance_rate_pct": round((present_count / len(attendance)) * 100.0, 2) if attendance else 100.0,
        "total_overtime_hours": round(sum(a.overtime_hours for a in attendance), 1),
        "skill_distribution": skill_counts,
    }


@router.get("/shifts/coverage")
def shift_coverage_summary(db: Session = Depends(get_db), _current_user: User = Depends(get_current_user)):
    """Summarize shift staffing coverage by shift type and assigned production line."""
    shifts = db.query(ShiftSchedule).all()
    by_shift = {"morning": 0, "afternoon": 0, "night": 0}
    by_line: dict[str, int] = {}
    unique_employees: dict[str, set[int]] = {"morning": set(), "afternoon": set(), "night": set()}

    for s in shifts:
        if s.shift_name in by_shift:
            by_shift[s.shift_name] += 1
            unique_employees[s.shift_name].add(s.employee_id)
        by_line[s.assigned_line] = by_line.get(s.assigned_line, 0) + 1

    return {
        "total_assignments": len(shifts),
        "assignments_by_shift": by_shift,
        "unique_operators_by_shift": {k: len(v) for k, v in unique_employees.items()},
        "assignments_by_line": by_line,
    }


@router.get("/analytics/departments")
def department_productivity_analytics(db: Session = Depends(get_db), _current_user: User = Depends(get_current_user)):
    """Compute per-department headcount, productivity average, and units produced vs target efficiency."""
    departments = db.query(Department).order_by(Department.id.asc()).all()
    employees = db.query(Employee).all()
    attendance = db.query(AttendanceRecord).all()

    units_by_emp: dict[int, int] = {}
    for a in attendance:
        units_by_emp[a.employee_id] = units_by_emp.get(a.employee_id, 0) + a.units_produced

    items = []
    for dept in departments:
        d_emps = [e for e in employees if e.department_id == dept.id]
        avg_prod = round(sum(e.productivity_score for e in d_emps) / len(d_emps), 2) if d_emps else 0.0
        total_units = sum(units_by_emp.get(e.id, 0) for e in d_emps)
        items.append(
            {
                "department_id": dept.id,
                "code": dept.code,
                "name": dept.name,
                "headcount": len(d_emps),
                "avg_productivity_score": avg_prod,
                "target_efficiency_pct": dept.target_efficiency_pct,
                "total_units_produced": total_units,
                "meets_target": avg_prod >= dept.target_efficiency_pct if d_emps else True,
            }
        )
    return {"items": items}


@router.get("/certifications", response_model=List[CertificationOut])
def list_certifications(
    employee_id: Optional[int] = None,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = db.query(OperatorCertification)
    if employee_id is not None:
        query = query.filter(OperatorCertification.employee_id == employee_id)
    return query.order_by(OperatorCertification.expires_on.asc()).all()


@router.post("/certifications", response_model=CertificationOut, status_code=status.HTTP_201_CREATED)
def create_certification(
    payload: CertificationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("workforce:write")),
):
    if not db.query(Employee).filter(Employee.id == payload.employee_id).first():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found")
    cert_status = "expired" if payload.expires_on < date.today() else "active"
    cert = OperatorCertification(**payload.model_dump(), status=cert_status)
    db.add(cert)
    log_audit(
        db,
        action="certification_issued",
        entity_type="operator_certification",
        user_id=current_user.id,
        username=current_user.username,
        details={"employee_id": payload.employee_id, "certification": payload.certification_name},
    )
    db.commit()
    db.refresh(cert)
    return cert


@router.get("/certifications/expiring", response_model=List[CertificationOut])
def list_expiring_certifications(
    within_days: int = Query(default=30, ge=1, le=365),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    cutoff = date.today() + timedelta(days=within_days)
    return (
        db.query(OperatorCertification)
        .filter(OperatorCertification.expires_on <= cutoff)
        .order_by(OperatorCertification.expires_on.asc())
        .all()
    )


@router.get("/training", response_model=List[TrainingSessionOut])
def list_training_sessions(
    employee_id: Optional[int] = None,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = db.query(TrainingSession)
    if employee_id is not None:
        query = query.filter(TrainingSession.employee_id == employee_id)
    return query.order_by(TrainingSession.session_date.desc()).all()


@router.post("/training", response_model=TrainingSessionOut, status_code=status.HTTP_201_CREATED)
def record_training_session(
    payload: TrainingSessionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("workforce:write")),
):
    if not db.query(Employee).filter(Employee.id == payload.employee_id).first():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found")
    session = TrainingSession(**payload.model_dump())
    db.add(session)
    log_audit(
        db,
        action="training_logged",
        entity_type="training_session",
        user_id=current_user.id,
        username=current_user.username,
        details={"employee_id": payload.employee_id, "course": payload.course_title},
    )
    db.commit()
    db.refresh(session)
    return session


@router.get("/employees/{emp_id}/summary")
def get_employee_summary(
    emp_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Return attendance, shift, overtime, certification, and training metrics for a single employee."""
    emp = db.query(Employee).filter(Employee.id == emp_id).first()
    if not emp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found")

    shifts = db.query(ShiftSchedule).filter(ShiftSchedule.employee_id == emp_id).all()
    att = db.query(AttendanceRecord).filter(AttendanceRecord.employee_id == emp_id).all()
    certs = db.query(OperatorCertification).filter(OperatorCertification.employee_id == emp_id).all()
    trainings = db.query(TrainingSession).filter(TrainingSession.employee_id == emp_id).all()

    present = sum(1 for a in att if a.status in ("present", "late"))
    return {
        "employee_id": emp.id,
        "employee_code": emp.employee_code,
        "full_name": emp.full_name,
        "job_title": emp.job_title,
        "status": emp.status,
        "productivity_score": emp.productivity_score,
        "shift_count": len(shifts),
        "attendance_rate_pct": round((present / len(att)) * 100.0, 2) if att else 100.0,
        "total_hours_worked": round(sum(a.hours_worked for a in att), 2),
        "total_overtime_hours": round(sum(a.overtime_hours for a in att), 2),
        "total_units_produced": sum(a.units_produced for a in att),
        "active_certifications": sum(1 for c in certs if c.status == "active"),
        "passed_trainings": sum(1 for t in trainings if t.passed),
    }
