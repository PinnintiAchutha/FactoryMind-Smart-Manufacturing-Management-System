"""Tests for Bill of Materials (BOM) and Material Requirements Planning (MRP) engine."""


def test_bom_crud_costing_and_mrp_po_conversion(client, auth_headers):
    headers = auth_headers("admin")

    # Seeded BOMs & initial MRP run exist
    boms = client.get("/api/v1/mrp/boms?active_only=true", headers=headers)
    assert boms.status_code == 200
    bom_list = boms.json()
    assert len(bom_list) >= 2

    cost = client.get(f"/api/v1/mrp/boms/{bom_list[0]['id']}/costing", headers=headers)
    assert cost.status_code == 200
    assert cost.json()["unit_material_cost"] > 0

    # Create new BOM version for product 3 (or product 1 v2.0)
    products = client.get("/api/v1/production/products", headers=headers).json()
    mats = client.get("/api/v1/inventory/materials", headers=headers).json()
    new_bom = client.post(
        "/api/v1/mrp/boms",
        headers=headers,
        json={
            "product_id": products[0]["id"],
            "version": "v2.0",
            "yield_pct": 99.0,
            "notes": "Optimized billet revision",
            "items": [
                {"raw_material_id": mats[0]["id"], "quantity_per_unit": 2.2, "scrap_allowance_pct": 1.5, "unit": "kg"}
            ],
        },
    )
    assert new_bom.status_code == 201
    bid = new_bom.json()["id"]

    # Duplicate version returns 409
    dup = client.post(
        "/api/v1/mrp/boms",
        headers=headers,
        json={
            "product_id": products[0]["id"],
            "version": "v2.0",
            "items": [{"raw_material_id": mats[0]["id"], "quantity_per_unit": 2.0, "unit": "kg"}],
        },
    )
    assert dup.status_code == 409

    # Update BOM
    upd = client.patch(f"/api/v1/mrp/boms/{bid}", headers=headers, json={"is_active": False})
    assert upd.status_code == 200
    assert upd.json()["is_active"] is False

    # Trigger fresh MRP explosion run
    run = client.post("/api/v1/mrp/runs", headers=headers, json={"horizon_days": 30})
    assert run.status_code == 201
    run_body = run.json()
    assert len(run_body["recommendations"]) >= 1

    # Convert an open shortage recommendation (if any) into a Purchase Order
    open_recs = [r for r in run_body["recommendations"] if r["status"] == "open" and r["suggested_order_qty"] > 0]
    if open_recs:
        whs = client.get("/api/v1/inventory/warehouses", headers=headers).json()
        po_res = client.post(
            f"/api/v1/mrp/recommendations/{open_recs[0]['id']}/convert-po",
            headers=headers,
            json={"warehouse_id": whs[0]["id"]},
        )
        assert po_res.status_code == 200
        assert po_res.json()["status"] == "ordered"

    runs = client.get("/api/v1/mrp/runs", headers=headers)
    assert runs.status_code == 200
    assert len(runs.json()) >= 2

    detail = client.get(f"/api/v1/mrp/runs/{run_body['id']}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["run_code"] == run_body["run_code"]
    assert client.get("/api/v1/mrp/runs/999999", headers=headers).status_code == 404
