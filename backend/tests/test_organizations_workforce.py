"""Multi-factory, department, and workforce management tests."""

from datetime import date


def test_factories_and_departments_crud(client, auth_headers):
    headers = auth_headers("admin")
    fac = client.post(
        "/api/v1/organizations/factories",
        headers=headers,
        json={
            "code": "FAC-BER-03",
            "name": "Berlin Robotics Plant",
            "location": "Adlershof, Berlin",
            "country": "Germany",
            "daily_capacity_units": 4800,
        },
    )
    assert fac.status_code == 201
    fid = fac.json()["id"]

    dept = client.post(
        "/api/v1/organizations/departments",
        headers=headers,
        json={
            "factory_id": fid,
            "code": "LASER",
            "name": "Laser Fabrication",
            "head_name": "Lukas Meyer",
            "target_efficiency_pct": 93.0,
        },
    )
    assert dept.status_code == 201
    assert dept.json()["factory_id"] == fid

    all_facs = client.get("/api/v1/organizations/factories", headers=headers).json()
    assert any(f["code"] == "FAC-BER-03" for f in all_facs)

    summary = client.get(f"/api/v1/organizations/factories/{all_facs[0]['id']}/summary", headers=headers)
    assert summary.status_code == 200
    assert summary.json()["department_count"] >= 1
    assert client.get("/api/v1/organizations/factories/999999/summary", headers=headers).status_code == 404


def test_workforce_employee_shift_attendance_and_analytics(client, auth_headers):
    headers = auth_headers("prod_mgr")
    depts = client.get("/api/v1/organizations/departments", headers=headers).json()
    dept_id = depts[0]["id"]

    emp = client.post(
        "/api/v1/workforce/employees",
        headers=headers,
        json={
            "employee_code": "EMP-TEST-99",
            "full_name": "Kiran Rao",
            "email": "kiran.rao@factorymind.io",
            "job_title": "Automation Specialist",
            "department_id": dept_id,
            "skills": ["PLC", "SCADA"],
            "hourly_rate": 32.0,
            "hire_date": date.today().isoformat(),
        },
    )
    assert emp.status_code == 201
    eid = emp.json()["id"]

    shift = client.post(
        "/api/v1/workforce/shifts",
        headers=headers,
        json={
            "employee_id": eid,
            "shift_date": date.today().isoformat(),
            "shift_name": "morning",
            "start_time": "06:00",
            "end_time": "14:00",
            "assigned_line": "Line-Z",
        },
    )
    assert shift.status_code == 201

    att = client.post(
        "/api/v1/workforce/attendance",
        headers=headers,
        json={
            "employee_id": eid,
            "work_date": date.today().isoformat(),
            "status": "present",
            "hours_worked": 8.0,
            "overtime_hours": 1.0,
            "units_produced": 190,
        },
    )
    assert att.status_code == 201

    analytics = client.get("/api/v1/workforce/analytics", headers=headers)
    assert analytics.status_code == 200
    assert analytics.json()["total_employees"] >= 1

    cov = client.get("/api/v1/workforce/shifts/coverage", headers=headers)
    assert cov.status_code == 200
    assert cov.json()["total_assignments"] >= 1
    assert "morning" in cov.json()["assignments_by_shift"]

    dept_perf = client.get("/api/v1/workforce/analytics/departments", headers=headers)
    assert dept_perf.status_code == 200
    assert len(dept_perf.json()["items"]) >= 1
    assert "avg_productivity_score" in dept_perf.json()["items"][0]
