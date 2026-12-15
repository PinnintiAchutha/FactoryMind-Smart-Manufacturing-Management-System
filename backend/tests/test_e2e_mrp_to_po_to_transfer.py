"""End-to-end workflow test: Product -> BOM -> Production Order -> MRP -> PO Receive -> Stock Transfer -> Shipment -> Invoice."""

from datetime import datetime, timedelta, timezone


def test_e2e_mrp_procurement_transfer_shipment_and_invoice(client, auth_headers):
    headers = auth_headers("admin")

    factories = client.get("/api/v1/organizations/factories", headers=headers).json()
    warehouses = client.get("/api/v1/inventory/warehouses", headers=headers).json()
    suppliers = client.get("/api/v1/inventory/suppliers", headers=headers).json()
    customers = client.get("/api/v1/customers", headers=headers).json()
    assert len(warehouses) >= 2

    fac_id = factories[0]["id"]
    wh1_id = warehouses[0]["id"]
    wh2_id = warehouses[1]["id"]

    # 1. Create dedicated raw material & small initial stock in WH1
    mat = client.post(
        "/api/v1/inventory/materials",
        headers=headers,
        json={
            "sku": "E2E-TI-BAR",
            "name": "Titanium Billet Rod",
            "category": "Alloys",
            "unit": "kg",
            "unit_cost": 40.0,
            "reorder_point": 50.0,
            "safety_stock": 20.0,
            "supplier_id": suppliers[0]["id"],
        },
    )
    assert mat.status_code == 201
    mat_id = mat.json()["id"]

    inv_item = client.post(
        "/api/v1/inventory/items",
        headers=headers,
        json={"warehouse_id": wh1_id, "raw_material_id": mat_id, "quantity_on_hand": 10.0, "bin_location": "Z-99"},
    )
    assert inv_item.status_code == 201

    # 2. Create finished product + routing + BOM
    prod = client.post(
        "/api/v1/production/products",
        headers=headers,
        json={"sku": "E2E-PRD-TI", "name": "Titanium Actuator Shaft", "category": "Precision", "unit_price": 450.0, "unit_cost": 180.0},
    )
    assert prod.status_code == 201
    prod_id = prod.json()["id"]

    step = client.post(
        f"/api/v1/production/products/{prod_id}/routing",
        headers=headers,
        json={"sequence_no": 10, "operation_name": "CNC Turn", "workcenter_type": "CNC", "setup_minutes": 20.0, "run_minutes_per_unit": 3.0},
    )
    assert step.status_code == 201

    bom = client.post(
        "/api/v1/mrp/boms",
        headers=headers,
        json={
            "product_id": prod_id,
            "version": "v1.0",
            "yield_pct": 100.0,
            "items": [{"raw_material_id": mat_id, "quantity_per_unit": 2.0, "scrap_allowance_pct": 0.0, "unit": "kg"}],
        },
    )
    assert bom.status_code == 201

    # 3. Create production order needing 100kg (only 10kg on hand)
    now = datetime.now(timezone.utc)
    due = (now + timedelta(days=5)).isoformat()
    order = client.post(
        "/api/v1/production/orders",
        headers=headers,
        json={"product_id": prod_id, "factory_id": fac_id, "target_quantity": 50, "priority": "high", "planned_start": now.isoformat(), "due_date": due},
    )
    assert order.status_code == 201
    order_id = order.json()["id"]

    est = client.get(f"/api/v1/production/orders/{order_id}/cycle-estimate", headers=headers)
    assert est.status_code == 200
    assert est.json()["total_estimated_hours"] > 0

    # 4. Run MRP explosion & convert shortage to PO
    mrp_run = client.post("/api/v1/mrp/runs", headers=headers, json={"horizon_days": 14})
    assert mrp_run.status_code == 201
    rec = next(r for r in mrp_run.json()["recommendations"] if r["raw_material_id"] == mat_id)
    assert rec["net_shortage"] >= 90.0

    conv = client.post(f"/api/v1/mrp/recommendations/{rec['id']}/convert-po", headers=headers, json={"warehouse_id": wh1_id})
    assert conv.status_code == 200
    po_id = conv.json()["purchase_order_id"]

    # 5. Receive PO & execute inter-warehouse stock transfer WH1 -> WH2
    recv = client.post(f"/api/v1/inventory/purchase-orders/{po_id}/receive", headers=headers)
    assert recv.status_code == 200

    tr = client.post(
        "/api/v1/inventory/transfers",
        headers=headers,
        json={"source_warehouse_id": wh1_id, "destination_warehouse_id": wh2_id, "raw_material_id": mat_id, "quantity": 25.0},
    )
    assert tr.status_code == 201
    comp = client.post(f"/api/v1/inventory/transfers/{tr.json()['id']}/complete", headers=headers)
    assert comp.status_code == 200
    assert comp.json()["status"] == "completed"

    # 6. Dispatch shipment and settle invoice
    shp = client.post(
        "/api/v1/shipments",
        headers=headers,
        json={"direction": "outbound", "warehouse_id": wh1_id, "carrier": "DHL Express", "tracking_code": "DHL-E2E-1", "freight_cost_usd": 190.0, "expected_arrival": due},
    )
    assert shp.status_code == 201
    assert client.patch(f"/api/v1/shipments/{shp.json()['id']}/deliver", headers=headers).status_code == 200

    inv = client.post(
        "/api/v1/finance/invoices",
        headers=headers,
        json={"customer_id": customers[0]["id"], "amount_usd": 4500.0, "due_date": due},
    )
    assert inv.status_code == 201
    paid = client.post(f"/api/v1/finance/invoices/{inv.json()['id']}/pay", headers=headers, json={"payment_usd": 4500.0})
    assert paid.status_code == 200
    assert paid.json()["status"] == "paid"
