"""Tests for single-department operational summary endpoint."""


def test_department_operational_summary(client, auth_headers):
    headers = auth_headers("admin")
    depts = client.get("/api/v1/organizations/departments", headers=headers).json()
    assert len(depts) >= 1
    did = depts[0]["id"]

    res = client.get(f"/api/v1/organizations/departments/{did}/summary", headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert body["department_id"] == did
    assert "employee_count" in body
    assert "avg_machine_health" in body

    assert client.get("/api/v1/organizations/departments/999999/summary", headers=headers).status_code == 404
