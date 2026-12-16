"""Tests for single-employee workforce attendance, shift, and training summary endpoint."""


def test_employee_operational_summary(client, auth_headers):
    headers = auth_headers("admin")
    emps = client.get("/api/v1/workforce/employees", headers=headers).json()
    assert len(emps) >= 1
    emp_id = emps[0]["id"]

    res = client.get(f"/api/v1/workforce/employees/{emp_id}/summary", headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert body["employee_id"] == emp_id
    assert "attendance_rate_pct" in body
    assert "active_certifications" in body

    assert client.get("/api/v1/workforce/employees/999999/summary", headers=headers).status_code == 404
