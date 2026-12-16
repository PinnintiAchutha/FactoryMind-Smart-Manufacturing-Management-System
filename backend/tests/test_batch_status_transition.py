"""Tests for validated production batch QC status transition workflow."""


def test_batch_status_transition_lifecycle(client, auth_headers):
    headers = auth_headers("admin")
    orders = client.get("/api/v1/production/orders", headers=headers).json()["items"]
    assert len(orders) >= 1
    order_id = orders[0]["id"]

    created = client.post(
        "/api/v1/production/batches",
        headers=headers,
        json={
            "production_order_id": order_id,
            "quantity_produced": 25,
            "quantity_rejected": 1,
            "status": "in_production",
            "raw_material_lot": "LOT-QC-94",
        },
    )
    assert created.status_code == 201
    batch_id = created.json()["id"]

    # Invalid direct jump in_production -> approved must be rejected
    bad_jump = client.patch(
        f"/api/v1/production/batches/{batch_id}/status?status=approved",
        headers=headers,
    )
    assert bad_jump.status_code == 400

    # Valid transition in_production -> qc_pending
    step1 = client.patch(
        f"/api/v1/production/batches/{batch_id}/status?status=qc_pending&reason=Run+finished",
        headers=headers,
    )
    assert step1.status_code == 200
    assert step1.json()["status"] == "qc_pending"

    # Valid transition qc_pending -> approved
    step2 = client.patch(
        f"/api/v1/production/batches/{batch_id}/status?status=approved",
        headers=headers,
    )
    assert step2.status_code == 200
    assert step2.json()["status"] == "approved"

    # Invalid transition approved -> in_production must be rejected
    bad_rev = client.patch(
        f"/api/v1/production/batches/{batch_id}/status?status=in_production",
        headers=headers,
    )
    assert bad_rev.status_code == 400
