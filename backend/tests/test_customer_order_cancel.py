"""Tests for customer sales order cancellation rules and 409 state guards."""

from datetime import datetime, timedelta, timezone


def test_customer_order_cancellation_guards(client, auth_headers):
    headers = auth_headers("admin")
    customers = client.get("/api/v1/customers", headers=headers).json()
    products = client.get("/api/v1/production/products", headers=headers).json()
    due = (datetime.now(timezone.utc) + timedelta(days=4)).isoformat()

    ord_res = client.post(
        "/api/v1/customers/orders",
        headers=headers,
        json={
            "customer_id": customers[0]["id"],
            "priority": "normal",
            "delivery_due_date": due,
            "items": [{"product_id": products[0]["id"], "quantity": 5, "unit_price": 100.0}],
        },
    )
    assert ord_res.status_code == 201
    oid = ord_res.json()["id"]

    c1 = client.post(f"/api/v1/customers/orders/{oid}/cancel", headers=headers)
    assert c1.status_code == 200
    assert c1.json()["status"] == "cancelled"

    # Second cancel fails with 409
    assert client.post(f"/api/v1/customers/orders/{oid}/cancel", headers=headers).status_code == 409
