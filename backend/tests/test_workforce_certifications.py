"""Tests for operator safety/equipment certifications and workforce training logs."""

from datetime import date, timedelta


def test_certifications_expiring_and_training_sessions(client, auth_headers):
    headers = auth_headers("admin")

    employees = client.get("/api/v1/workforce/employees", headers=headers).json()
    assert len(employees) >= 1
    emp_id = employees[0]["id"]

    soon = (date.today() + timedelta(days=10)).isoformat()
    issued = (date.today() - timedelta(days=355)).isoformat()

    c_res = client.post(
        "/api/v1/workforce/certifications",
        headers=headers,
        json={
            "employee_id": emp_id,
            "certification_name": "ISO Lockout-Tagout Level 2",
            "machine_category": "CNC",
            "issued_on": issued,
            "expires_on": soon,
        },
    )
    assert c_res.status_code == 201
    cert = c_res.json()
    assert cert["status"] == "active"

    exp_res = client.get("/api/v1/workforce/certifications/expiring?within_days=30", headers=headers)
    assert exp_res.status_code == 200
    assert any(c["id"] == cert["id"] for c in exp_res.json())

    tr_res = client.post(
        "/api/v1/workforce/training",
        headers=headers,
        json={
            "employee_id": emp_id,
            "course_title": "5-Axis Safety & Spindle Calibration",
            "instructor": "M. Kulkarni",
            "session_date": date.today().isoformat(),
            "duration_hours": 4.0,
            "assessment_score": 94.5,
            "passed": True,
        },
    )
    assert tr_res.status_code == 201
    assert tr_res.json()["passed"] is True

    list_tr = client.get(f"/api/v1/workforce/training?employee_id={emp_id}", headers=headers)
    assert list_tr.status_code == 200
    assert len(list_tr.json()) >= 1
