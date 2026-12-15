"""Tests for precision machine calibration records and overdue tracking."""

from datetime import datetime, timedelta, timezone


def test_machine_calibration_history_and_overdue_filter(client, auth_headers):
    headers = auth_headers("admin")

    machines = client.get("/api/v1/machines", headers=headers).json()
    assert len(machines) >= 1
    m_id = machines[0]["id"]

    future_due = (datetime.now(timezone.utc) + timedelta(days=90)).isoformat()
    past_due = (datetime.now(timezone.utc) - timedelta(days=5)).isoformat()

    ok_res = client.post(
        f"/api/v1/machines/{m_id}/calibrations",
        headers=headers,
        json={
            "standard_reference": "ISO-230-2",
            "calibrated_by": "MetroLab Engineers",
            "due_date": future_due,
            "deviation_pct": 0.12,
            "passed": True,
            "notes": "Laser interferometer passed",
        },
    )
    assert ok_res.status_code == 201

    overdue_res = client.post(
        f"/api/v1/machines/{m_id}/calibrations",
        headers=headers,
        json={
            "standard_reference": "ISO-230-2",
            "calibrated_by": "MetroLab Engineers",
            "due_date": past_due,
            "deviation_pct": 1.85,
            "passed": False,
            "notes": "Backlash outside tolerance",
        },
    )
    assert overdue_res.status_code == 201

    hist = client.get(f"/api/v1/machines/{m_id}/calibrations", headers=headers)
    assert hist.status_code == 200
    assert len(hist.json()) >= 2

    overdue_list = client.get("/api/v1/machines/calibrations/overdue", headers=headers)
    assert overdue_list.status_code == 200
    assert any(item["id"] == overdue_res.json()["id"] for item in overdue_list.json())
