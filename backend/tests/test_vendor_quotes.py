"""Tests for supplier RFQ quotes and multi-vendor price/reliability comparison."""

from datetime import datetime, timedelta, timezone


def test_supplier_quotes_and_rfq_comparison(client, auth_headers):
    headers = auth_headers("admin")

    suppliers = client.get("/api/v1/inventory/suppliers", headers=headers).json()
    materials = client.get("/api/v1/inventory/materials", headers=headers).json()
    assert len(suppliers) >= 1
    assert len(materials) >= 1

    mat_id = materials[0]["id"]
    sup1_id = suppliers[0]["id"]
    sup2_id = suppliers[1]["id"] if len(suppliers) > 1 else sup1_id
    expiry = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()

    q1 = client.post(
        "/api/v1/inventory/quotes",
        headers=headers,
        json={
            "supplier_id": sup1_id,
            "raw_material_id": mat_id,
            "unit_price_usd": 8.5,
            "lead_time_days": 5,
            "min_order_qty": 50.0,
            "valid_until": expiry,
        },
    )
    assert q1.status_code == 201

    q2 = client.post(
        "/api/v1/inventory/quotes",
        headers=headers,
        json={
            "supplier_id": sup2_id,
            "raw_material_id": mat_id,
            "unit_price_usd": 6.2,
            "lead_time_days": 9,
            "min_order_qty": 100.0,
            "valid_until": expiry,
        },
    )
    assert q2.status_code == 201

    cmp = client.get(f"/api/v1/inventory/quotes/compare/{mat_id}?order_qty=200", headers=headers)
    assert cmp.status_code == 200
    quotes = cmp.json()["quotes"]
    assert len(quotes) >= 2
    assert quotes[0]["unit_price_usd"] == 6.2
    assert quotes[0]["total_cost_for_qty_usd"] == 1240.0
