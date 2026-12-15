"""Tests for MRO spare parts inventory, consumption ledger, and MTBF/MTTR analytics."""


def test_spare_parts_consumption_and_mtbf(client, auth_headers):
    headers = auth_headers("admin")

    # Create spare part
    sp_res = client.post(
        "/api/v1/maintenance/spare-parts",
        headers=headers,
        json={
            "part_number": "SP-BRG-6205",
            "name": "High-Speed Spindle Bearing",
            "compatible_machine_type": "CNC",
            "quantity_on_hand": 10,
            "reorder_point": 3,
            "unit_cost_usd": 45.0,
        },
    )
    assert sp_res.status_code == 201
    part = sp_res.json()

    # Duplicate returns 409
    dup_res = client.post(
        "/api/v1/maintenance/spare-parts",
        headers=headers,
        json={"part_number": "SP-BRG-6205", "name": "Duplicate", "quantity_on_hand": 1},
    )
    assert dup_res.status_code == 409

    # Pick seeded maintenance ticket
    records = client.get("/api/v1/maintenance", headers=headers).json()
    assert len(records) >= 1
    rec_id = records[0]["id"]
    orig_cost = records[0]["cost"]

    # Over-consumption rejected with 400
    over_res = client.post(
        f"/api/v1/maintenance/{rec_id}/parts-used",
        headers=headers,
        json={"spare_part_id": part["id"], "quantity_used": 99},
    )
    assert over_res.status_code == 400

    # Valid consumption decrements stock and increments ticket cost
    use_res = client.post(
        f"/api/v1/maintenance/{rec_id}/parts-used",
        headers=headers,
        json={"spare_part_id": part["id"], "quantity_used": 2},
    )
    assert use_res.status_code == 201
    assert use_res.json()["total_cost_usd"] == 90.0

    parts_after = client.get("/api/v1/maintenance/spare-parts", headers=headers).json()
    updated_part = next(p for p in parts_after if p["id"] == part["id"])
    assert updated_part["quantity_on_hand"] == 8

    recs_after = client.get("/api/v1/maintenance", headers=headers).json()
    updated_rec = next(r for r in recs_after if r["id"] == rec_id)
    assert updated_rec["cost"] == round(orig_cost + 90.0, 2)

    # MTBF endpoint
    mtbf = client.get("/api/v1/maintenance/analytics/mtbf", headers=headers)
    assert mtbf.status_code == 200
    assert len(mtbf.json()["items"]) >= 1
