"""Integration tests for supply chain shipments, checkpoint tracking, and SLA analytics."""

from datetime import datetime, timedelta, timezone


def test_shipment_lifecycle_and_on_time_analytics(client, auth_headers):
    headers = auth_headers("admin")

    warehouses = client.get("/api/v1/inventory/warehouses", headers=headers).json()
    assert len(warehouses) >= 1
    wh_id = warehouses[0]["id"]

    eta = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()
    create_res = client.post(
        "/api/v1/shipments",
        headers=headers,
        json={
            "direction": "outbound",
            "warehouse_id": wh_id,
            "carrier": "Maersk Ground",
            "tracking_code": "MSK-778899",
            "freight_cost_usd": 650.0,
            "weight_kg": 310.0,
            "expected_arrival": eta,
            "notes": "Priority export batch",
        },
    )
    assert create_res.status_code == 201
    shp = create_res.json()
    assert shp["status"] == "packed"
    assert len(shp["events"]) == 1

    ev_res = client.post(
        f"/api/v1/shipments/{shp['id']}/events",
        headers=headers,
        json={"location": "Mumbai Port Hub", "event_status": "in_transit", "details": "Cleared customs"},
    )
    assert ev_res.status_code == 200
    assert ev_res.json()["status"] == "in_transit"
    assert len(ev_res.json()["events"]) == 2

    deliv_res = client.patch(f"/api/v1/shipments/{shp['id']}/deliver", headers=headers)
    assert deliv_res.status_code == 200
    assert deliv_res.json()["status"] == "delivered"
    assert deliv_res.json()["delivered_at"] is not None

    list_res = client.get("/api/v1/shipments?status=delivered", headers=headers)
    assert list_res.status_code == 200
    assert any(item["id"] == shp["id"] for item in list_res.json())

    stats_res = client.get("/api/v1/shipments/analytics/on-time", headers=headers)
    assert stats_res.status_code == 200
    stats = stats_res.json()
    assert stats["total_shipments"] >= 1
    assert stats["delivered_count"] >= 1
    assert stats["on_time_rate_pct"] >= 0.0
    assert stats["total_freight_usd"] >= 650.0
