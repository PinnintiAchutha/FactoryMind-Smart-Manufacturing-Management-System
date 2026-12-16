"""Tests for product manufacturing routing steps and order cycle time estimation."""


def test_product_routing_and_order_cycle_estimate(client, auth_headers):
    headers = auth_headers("admin")

    orders = client.get("/api/v1/production/orders", headers=headers).json()["items"]
    assert len(orders) >= 1
    order = orders[0]
    prod_id = order["product_id"]

    # Add two routing operations
    s1 = client.post(
        f"/api/v1/production/products/{prod_id}/routing",
        headers=headers,
        json={
            "sequence_no": 10,
            "operation_name": "Rough CNC Milling",
            "workcenter_type": "CNC",
            "setup_minutes": 25.0,
            "run_minutes_per_unit": 1.8,
        },
    )
    assert s1.status_code == 201

    s2 = client.post(
        f"/api/v1/production/products/{prod_id}/routing",
        headers=headers,
        json={
            "sequence_no": 20,
            "operation_name": "Precision Grinding",
            "workcenter_type": "Grinder",
            "setup_minutes": 15.0,
            "run_minutes_per_unit": 1.2,
        },
    )
    assert s2.status_code == 201

    routing = client.get(f"/api/v1/production/products/{prod_id}/routing", headers=headers)
    assert routing.status_code == 200
    assert len(routing.json()) >= 2

    est = client.get(f"/api/v1/production/orders/{order['id']}/cycle-estimate", headers=headers)
    assert est.status_code == 200
    body = est.json()
    assert body["source"] == "routing_steps"
    assert body["total_setup_minutes"] >= 40.0
    assert body["run_minutes_per_unit"] >= 3.0
    assert body["total_estimated_hours"] > 0.0
