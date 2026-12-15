"""Tests for purchase order cancellation rules and conflict handling."""

from datetime import datetime, timedelta, timezone


def test_purchase_order_cancellation_guards(client, auth_headers):
    headers = auth_headers("admin")

    suppliers = client.get("/api/v1/inventory/suppliers", headers=headers).json()
    warehouses = client.get("/api/v1/inventory/warehouses", headers=headers).json()
    materials = client.get("/api/v1/inventory/materials", headers=headers).json()
    eta = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()

    # Create PO to cancel
    po1 = client.post(
        "/api/v1/inventory/purchase-orders",
        headers=headers,
        json={
            "supplier_id": suppliers[0]["id"],
            "warehouse_id": warehouses[0]["id"],
            "expected_delivery": eta,
            "items": [{"raw_material_id": materials[0]["id"], "quantity": 25.0, "unit_cost": 10.0}],
        },
    ).json()
    assert po1["status"] == "ordered"

    c1 = client.post(f"/api/v1/inventory/purchase-orders/{po1['id']}/cancel", headers=headers)
    assert c1.status_code == 200
    assert c1.json()["status"] == "cancelled"

    # Re-cancelling -> 409
    c2 = client.post(f"/api/v1/inventory/purchase-orders/{po1['id']}/cancel", headers=headers)
    assert c2.status_code == 409

    # Create PO, receive it, then cancelling -> 409
    po2 = client.post(
        "/api/v1/inventory/purchase-orders",
        headers=headers,
        json={
            "supplier_id": suppliers[0]["id"],
            "warehouse_id": warehouses[0]["id"],
            "expected_delivery": eta,
            "items": [{"raw_material_id": materials[0]["id"], "quantity": 10.0, "unit_cost": 10.0}],
        },
    ).json()
    assert client.post(f"/api/v1/inventory/purchase-orders/{po2['id']}/receive", headers=headers).status_code == 200
    c3 = client.post(f"/api/v1/inventory/purchase-orders/{po2['id']}/cancel", headers=headers)
    assert c3.status_code == 409
