"""Tests for dashboard shift-level OEE and workload breakdown analytics."""


def test_dashboard_oee_shift_breakdown(client, auth_headers):
    headers = auth_headers("admin")
    res = client.get("/api/v1/dashboard/oee-breakdown", headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert "total_schedules" in body
    assert set(body["by_shift"].keys()) == {"morning", "afternoon", "night"}
