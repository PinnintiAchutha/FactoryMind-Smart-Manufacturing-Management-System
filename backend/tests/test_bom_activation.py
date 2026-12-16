"""Tests for exclusive BOM version activation per product."""


def test_bom_version_activation_exclusivity(client, auth_headers):
    headers = auth_headers("admin")
    products = client.get("/api/v1/production/products", headers=headers).json()
    mats = client.get("/api/v1/inventory/materials", headers=headers).json()
    prod_id = products[0]["id"]

    rev = client.post(
        "/api/v1/mrp/boms",
        headers=headers,
        json={
            "product_id": prod_id,
            "version": "v9.9-opt",
            "yield_pct": 99.5,
            "items": [{"raw_material_id": mats[0]["id"], "quantity_per_unit": 1.5, "unit": "kg"}],
        },
    )
    assert rev.status_code == 201
    rev_id = rev.json()["id"]

    act = client.post(f"/api/v1/mrp/boms/{rev_id}/activate", headers=headers)
    assert act.status_code == 200
    assert act.json()["is_active"] is True

    active_boms = client.get(f"/api/v1/mrp/boms?product_id={prod_id}&active_only=true", headers=headers).json()
    assert len(active_boms) == 1
    assert active_boms[0]["id"] == rev_id
