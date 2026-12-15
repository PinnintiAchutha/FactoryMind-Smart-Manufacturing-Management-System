"""Tests for customer credit limits, account updates, and SLA/credit risk analytics."""

from datetime import datetime, timedelta, timezone


def test_customer_credit_limit_and_sla_risk(client, auth_headers):
    headers = auth_headers("admin")

    # Create fresh customer with tight credit limit
    cust_res = client.post(
        "/api/v1/customers",
        headers=headers,
        json={
            "customer_code": "CUS-SLA-01",
            "name": "Titan Aero Components",
            "industry": "Aerospace",
            "contact_name": "R. Patel",
            "email": "rpatel@titanaero.example",
            "phone": "+91-9000011223",
            "tier": "enterprise",
            "credit_limit_usd": 5000.0,
        },
    )
    assert cust_res.status_code == 201
    cust_id = cust_res.json()["id"]

    # Adjust credit limit down via PATCH
    patch_res = client.patch(
        f"/api/v1/customers/{cust_id}",
        headers=headers,
        json={"credit_limit_usd": 1000.0},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["credit_limit_usd"] == 1000.0

    # Place overdue high-value order exceeding 85% credit limit
    products = client.get("/api/v1/production/products", headers=headers).json()
    past_due = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
    ord_res = client.post(
        "/api/v1/customers/orders",
        headers=headers,
        json={
            "customer_id": cust_id,
            "priority": "urgent",
            "delivery_due_date": past_due,
            "items": [{"product_id": products[0]["id"], "quantity": 10, "unit_price": 150.0}],
        },
    )
    assert ord_res.status_code == 201

    risk_res = client.get("/api/v1/customers/reports/sla-risk", headers=headers)
    assert risk_res.status_code == 200
    risk = risk_res.json()
    assert risk["overdue_order_count"] >= 1
    assert any(a["customer_id"] == cust_id and a["utilization_pct"] >= 100.0 for a in risk["credit_alerts"])
