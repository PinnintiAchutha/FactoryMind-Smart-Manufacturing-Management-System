"""Inventory, warehouse, procurement, quality inspections, defects, and CAPA tests."""

from datetime import datetime, timedelta, timezone


def test_inventory_movements_and_purchase_order_receive(client, auth_headers):
    headers = auth_headers("inv_mgr")
    whs = client.get("/api/v1/inventory/warehouses", headers=headers).json()
    sups = client.get("/api/v1/inventory/suppliers", headers=headers).json()
    mats = client.get("/api/v1/inventory/materials", headers=headers).json()
    items = client.get("/api/v1/inventory/items", headers=headers).json()

    item_id = items[0]["id"]
    initial_qty = items[0]["quantity_on_hand"]

    # Consumption reduces stock
    cons = client.post(
        "/api/v1/inventory/movements",
        headers=headers,
        json={
            "inventory_item_id": item_id,
            "movement_type": "consumption",
            "quantity": 10.0,
            "reference_number": "TST-CONS-1",
        },
    )
    assert cons.status_code == 201

    # Excessive consumption rejected
    bad = client.post(
        "/api/v1/inventory/movements",
        headers=headers,
        json={"inventory_item_id": item_id, "movement_type": "outbound", "quantity": 999999.0},
    )
    assert bad.status_code == 400

    # Create & Receive PO updates stock
    po = client.post(
        "/api/v1/inventory/purchase-orders",
        headers=headers,
        json={
            "supplier_id": sups[0]["id"],
            "warehouse_id": whs[0]["id"],
            "expected_delivery": (datetime.now(timezone.utc) + timedelta(days=3)).isoformat(),
            "items": [{"raw_material_id": mats[0]["id"], "quantity": 50.0, "unit_cost": 6.4}],
        },
    )
    assert po.status_code == 201
    po_id = po.json()["id"]

    rec = client.post(f"/api/v1/inventory/purchase-orders/{po_id}/receive", headers=headers)
    assert rec.status_code == 200
    assert rec.json()["status"] == "received"

    items_after = client.get("/api/v1/inventory/items", headers=headers).json()
    updated_item = next(i for i in items_after if i["id"] == item_id)
    assert updated_item["quantity_on_hand"] == initial_qty - 10.0 + 50.0

    val = client.get("/api/v1/inventory/valuation", headers=headers)
    assert val.status_code == 200
    assert val.json()["total_valuation_usd"] > 0

    scorecards = client.get("/api/v1/inventory/suppliers/scorecards", headers=headers)
    assert scorecards.status_code == 200
    assert len(scorecards.json()["items"]) >= 2
    assert "tier" in scorecards.json()["items"][0]

    low_alerts = client.get("/api/v1/inventory/alerts/low-stock", headers=headers)
    assert low_alerts.status_code == 200
    assert "alert_count" in low_alerts.json()
    assert "items" in low_alerts.json()

    wh_sum = client.get("/api/v1/inventory/warehouses/summary", headers=headers)
    assert wh_sum.status_code == 200
    assert len(wh_sum.json()["items"]) >= 2
    assert "valuation_usd" in wh_sum.json()["items"][0]


def test_quality_inspection_defect_capa_and_traceability(client, auth_headers):
    headers = auth_headers("qc_mgr")
    batches = client.get("/api/v1/production/batches", headers=headers).json()
    batch = batches[0]

    # Failed inspection quarantines batch and generates alert
    ins = client.post(
        "/api/v1/quality/inspections",
        headers=headers,
        json={
            "batch_id": batch["id"],
            "inspector_name": "QC Tester",
            "sample_size": 20,
            "passed_count": 14,
            "rejected_count": 6,
            "notes": "Surface pitting",
        },
    )
    assert ins.status_code == 201
    assert ins.json()["result"] == "failed"
    ins_id = ins.json()["id"]

    defect = client.post(
        "/api/v1/quality/defects",
        headers=headers,
        json={
            "inspection_id": ins_id,
            "defect_type": "surface",
            "severity": "major",
            "quantity": 6,
            "root_cause": "Coolant nozzle blockage",
            "disposition": "rework",
        },
    )
    assert defect.status_code == 201
    did = defect.json()["id"]

    capa = client.post(
        "/api/v1/quality/capa",
        headers=headers,
        json={
            "defect_id": did,
            "action_title": "Flush coolant lines",
            "owner_name": "Rohan Deshmukh",
            "due_date": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat(),
        },
    )
    assert capa.status_code == 201
    cid = capa.json()["id"]

    closed = client.patch(
        f"/api/v1/quality/capa/{cid}",
        headers=headers,
        json={"status": "closed", "verification_notes": "Verified clean"},
    )
    assert closed.status_code == 200
    assert closed.json()["status"] == "closed"

    trace = client.get(f"/api/v1/quality/traceability/{batch['batch_number']}", headers=headers)
    assert trace.status_code == 200
    assert len(trace.json()["inspections"]) >= 1
    assert len(trace.json()["corrective_actions"]) >= 1
