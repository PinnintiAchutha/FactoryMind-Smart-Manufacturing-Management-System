"""Tests for machines overdue/high-risk maintenance screening endpoint."""

from datetime import datetime, timedelta, timezone


def test_machines_maintenance_due_screening(client, auth_headers):
    headers = auth_headers("admin")
    machines = client.get("/api/v1/machines", headers=headers).json()
    assert len(machines) >= 1
    mid = machines[0]["id"]

    # Set next_maintenance_due in the past and lower health_score
    past = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
    upd = client.patch(
        f"/api/v1/machines/{mid}",
        headers=headers,
        json={"next_maintenance_due": past, "health_score": 58.0, "failure_risk_level": "high"},
    )
    assert upd.status_code == 200

    res = client.get("/api/v1/machines/analytics/maintenance-due?health_threshold=65", headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert body["due_count"] >= 1
    assert any(item["machine_id"] == mid and item["overdue_schedule"] is True for item in body["items"])
