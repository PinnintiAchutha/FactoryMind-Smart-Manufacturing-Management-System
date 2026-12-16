"""Tests for overdue and delayed shipment alert filtering."""

from datetime import datetime, timedelta, timezone


def test_delayed_shipments_alert_endpoint(client, auth_headers):
    headers = auth_headers("admin")
    warehouses = client.get("/api/v1/inventory/warehouses", headers=headers).json()
    wh_id = warehouses[0]["id"]

    overdue_eta = (datetime.now(timezone.utc) - timedelta(hours=6)).isoformat()
    future_eta = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()

    overdue = client.post(
        "/api/v1/shipments",
        headers=headers,
        json={
            "direction": "outbound",
            "warehouse_id": wh_id,
            "carrier": "DHL Express",
            "tracking_code": "DHL-OVERDUE-1",
            "expected_arrival": overdue_eta,
        },
    )
    assert overdue.status_code == 201
    overdue_id = overdue.json()["id"]

    flagged = client.post(
        "/api/v1/shipments",
        headers=headers,
        json={
            "direction": "inbound",
            "warehouse_id": wh_id,
            "carrier": "FedEx Freight",
            "tracking_code": "FDX-FLAG-2",
            "expected_arrival": future_eta,
        },
    )
    assert flagged.status_code == 201
    flagged_id = flagged.json()["id"]

    ev = client.post(
        f"/api/v1/shipments/{flagged_id}/events",
        headers=headers,
        json={"location": "Regional Hub", "event_status": "delayed", "details": "Weather hold"},
    )
    assert ev.status_code == 200

    res = client.get("/api/v1/shipments/delayed", headers=headers)
    assert res.status_code == 200
    ids = {item["id"] for item in res.json()}
    assert overdue_id in ids
    assert flagged_id in ids

    delivered = client.patch(f"/api/v1/shipments/{flagged_id}/deliver", headers=headers)
    assert delivered.status_code == 200
    res_after = client.get("/api/v1/shipments/delayed", headers=headers)
    ids_after = {item["id"] for item in res_after.json()}
    assert flagged_id not in ids_after
