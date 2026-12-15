"""Tests for Accounts Receivable customer invoices, payments, and AR aging buckets."""

from datetime import datetime, timedelta, timezone


def test_invoices_payments_and_ar_aging(client, auth_headers):
    headers = auth_headers("admin")

    customers = client.get("/api/v1/customers", headers=headers).json()
    assert len(customers) >= 1
    cust_id = customers[0]["id"]

    due_45_ago = (datetime.now(timezone.utc) - timedelta(days=45)).isoformat()
    inv_res = client.post(
        "/api/v1/finance/invoices",
        headers=headers,
        json={"customer_id": cust_id, "amount_usd": 2000.0, "due_date": due_45_ago, "notes": "Batch shipment billing"},
    )
    assert inv_res.status_code == 201
    inv = inv_res.json()
    assert inv["status"] == "open"

    # Partial payment
    p1 = client.post(f"/api/v1/finance/invoices/{inv['id']}/pay", headers=headers, json={"payment_usd": 500.0})
    assert p1.status_code == 200
    assert p1.json()["status"] == "partial"
    assert p1.json()["paid_amount_usd"] == 500.0

    # Check AR aging places remaining $1500 in 31_60_days bucket
    aging = client.get("/api/v1/finance/aging", headers=headers)
    assert aging.status_code == 200
    assert aging.json()["buckets"]["31_60_days"] >= 1500.0

    # Settle remaining balance
    p2 = client.post(f"/api/v1/finance/invoices/{inv['id']}/pay", headers=headers, json={"payment_usd": 1500.0})
    assert p2.status_code == 200
    assert p2.json()["status"] == "paid"
    assert p2.json()["paid_at"] is not None

    # Duplicate payment on paid invoice returns 409
    p3 = client.post(f"/api/v1/finance/invoices/{inv['id']}/pay", headers=headers, json={"payment_usd": 10.0})
    assert p3.status_code == 409
