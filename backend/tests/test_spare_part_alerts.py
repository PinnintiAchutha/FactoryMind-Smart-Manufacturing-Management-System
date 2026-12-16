"""Tests for MRO spare part reorder alerts and restock cost estimation."""


def test_spare_part_reorder_alerts_endpoint(client, auth_headers):
    headers = auth_headers("admin")

    low_res = client.post(
        "/api/v1/maintenance/spare-parts",
        headers=headers,
        json={
            "part_number": "MRO-LOW-901",
            "name": "Servo Encoder Belt",
            "compatible_machine_type": "CNC Mill",
            "quantity_on_hand": 2,
            "reorder_point": 5,
            "unit_cost_usd": 45.0,
        },
    )
    assert low_res.status_code == 201
    low_id = low_res.json()["id"]

    ok_res = client.post(
        "/api/v1/maintenance/spare-parts",
        headers=headers,
        json={
            "part_number": "MRO-OK-902",
            "name": "Cooling Filter Pad",
            "compatible_machine_type": "Universal",
            "quantity_on_hand": 25,
            "reorder_point": 5,
            "unit_cost_usd": 12.0,
        },
    )
    assert ok_res.status_code == 201
    ok_id = ok_res.json()["id"]

    alerts_res = client.get("/api/v1/maintenance/spare-parts/alerts", headers=headers)
    assert alerts_res.status_code == 200
    body = alerts_res.json()
    assert body["alert_count"] >= 1
    assert body["total_estimated_restock_cost_usd"] > 0

    alert_ids = {item["id"] for item in body["items"]}
    assert low_id in alert_ids
    assert ok_id not in alert_ids

    low_item = next(item for item in body["items"] if item["id"] == low_id)
    assert low_item["deficit"] == 3
    assert low_item["recommended_order_qty"] == 8
    assert low_item["estimated_restock_cost_usd"] == 360.0
