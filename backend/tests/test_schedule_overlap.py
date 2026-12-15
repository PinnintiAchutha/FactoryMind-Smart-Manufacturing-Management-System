"""Tests for production machine schedule time-window validation and overlap conflict detection."""

from datetime import datetime, timedelta, timezone


def test_machine_schedule_window_and_overlap_conflict(client, auth_headers):
    headers = auth_headers("admin")

    orders = client.get("/api/v1/production/orders", headers=headers).json()["items"]
    machines = client.get("/api/v1/machines", headers=headers).json()
    assert len(orders) >= 1 and len(machines) >= 1

    order_id = orders[0]["id"]
    machine_id = machines[-1]["id"]
    base = datetime(2028, 6, 15, 8, 0, tzinfo=timezone.utc)

    # Inverted timestamps -> 400
    bad_res = client.post(
        "/api/v1/production/schedules",
        headers=headers,
        json={
            "production_order_id": order_id,
            "machine_id": machine_id,
            "shift_name": "morning",
            "allocated_units": 50,
            "scheduled_start": (base + timedelta(hours=4)).isoformat(),
            "scheduled_end": base.isoformat(),
        },
    )
    assert bad_res.status_code == 400

    # Valid schedule -> 201
    ok_res = client.post(
        "/api/v1/production/schedules",
        headers=headers,
        json={
            "production_order_id": order_id,
            "machine_id": machine_id,
            "shift_name": "morning",
            "allocated_units": 50,
            "scheduled_start": base.isoformat(),
            "scheduled_end": (base + timedelta(hours=4)).isoformat(),
        },
    )
    assert ok_res.status_code == 201

    # Overlapping window on same machine -> 409
    conflict_res = client.post(
        "/api/v1/production/schedules",
        headers=headers,
        json={
            "production_order_id": order_id,
            "machine_id": machine_id,
            "shift_name": "afternoon",
            "allocated_units": 30,
            "scheduled_start": (base + timedelta(hours=2)).isoformat(),
            "scheduled_end": (base + timedelta(hours=6)).isoformat(),
        },
    )
    assert conflict_res.status_code == 409
