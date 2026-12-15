"""Tests for inter-warehouse and inter-factory stock transfers."""


def test_interplant_stock_transfer_workflow(client, auth_headers):
    headers = auth_headers("admin")

    warehouses = client.get("/api/v1/inventory/warehouses", headers=headers).json()
    items = client.get("/api/v1/inventory/items", headers=headers).json()
    assert len(warehouses) >= 2
    assert len(items) >= 1

    src_item = max(items, key=lambda x: x["quantity_on_hand"])
    src_wh_id = src_item["warehouse_id"]
    dest_wh = next(w for w in warehouses if w["id"] != src_wh_id)
    qty = min(5.0, round(src_item["quantity_on_hand"] / 2.0, 2))
    assert qty > 0

    # Same warehouse rejected
    bad_wh = client.post(
        "/api/v1/inventory/transfers",
        headers=headers,
        json={
            "source_warehouse_id": src_wh_id,
            "destination_warehouse_id": src_wh_id,
            "raw_material_id": src_item["raw_material_id"],
            "quantity": qty,
        },
    )
    assert bad_wh.status_code == 400

    # Insufficient stock rejected
    over_res = client.post(
        "/api/v1/inventory/transfers",
        headers=headers,
        json={
            "source_warehouse_id": src_wh_id,
            "destination_warehouse_id": dest_wh["id"],
            "raw_material_id": src_item["raw_material_id"],
            "quantity": src_item["quantity_on_hand"] + 99999.0,
        },
    )
    assert over_res.status_code == 400

    # Valid transfer creation & completion
    cr_res = client.post(
        "/api/v1/inventory/transfers",
        headers=headers,
        json={
            "source_warehouse_id": src_wh_id,
            "destination_warehouse_id": dest_wh["id"],
            "raw_material_id": src_item["raw_material_id"],
            "quantity": qty,
            "notes": "Rebalance plant safety buffer",
        },
    )
    assert cr_res.status_code == 201
    tr = cr_res.json()
    assert tr["status"] == "pending"

    comp_res = client.post(f"/api/v1/inventory/transfers/{tr['id']}/complete", headers=headers)
    assert comp_res.status_code == 200
    assert comp_res.json()["status"] == "completed"

    # Re-completion blocked with 409
    dup_comp = client.post(f"/api/v1/inventory/transfers/{tr['id']}/complete", headers=headers)
    assert dup_comp.status_code == 409

    # Source stock decreased
    items_after = client.get("/api/v1/inventory/items", headers=headers).json()
    src_after = next(i for i in items_after if i["id"] == src_item["id"])
    assert round(src_after["quantity_on_hand"], 2) == round(src_item["quantity_on_hand"] - qty, 2)
