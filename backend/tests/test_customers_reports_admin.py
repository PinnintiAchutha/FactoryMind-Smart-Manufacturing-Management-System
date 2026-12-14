"""Customer orders, CSV/PDF reports, notifications, and database backup tests."""

from datetime import datetime, timedelta, timezone


def test_customer_order_lifecycle_and_summary(client, auth_headers):
    headers = auth_headers("prod_mgr")
    custs = client.get("/api/v1/customers", headers=headers).json()
    prods = client.get("/api/v1/production/products", headers=headers).json()

    order = client.post(
        "/api/v1/customers/orders",
        headers=headers,
        json={
            "customer_id": custs[0]["id"],
            "priority": "urgent",
            "delivery_due_date": (datetime.now(timezone.utc) + timedelta(days=5)).isoformat(),
            "items": [{"product_id": prods[0]["id"], "quantity": 10}],
        },
    )
    assert order.status_code == 201
    oid = order.json()["id"]

    delivered = client.patch(f"/api/v1/customers/orders/{oid}", headers=headers, json={"status": "delivered"})
    assert delivered.status_code == 200
    assert delivered.json()["status"] == "delivered"

    summary = client.get("/api/v1/customers/reports/summary", headers=headers)
    assert summary.status_code == 200
    assert summary.json()["total_orders"] >= 1

    by_tier = client.get("/api/v1/customers/reports/by-tier", headers=headers)
    assert by_tier.status_code == 200
    assert len(by_tier.json()["items"]) >= 1
    assert "revenue_usd" in by_tier.json()["items"][0]


def test_reports_preview_csv_and_pdf_exports(client, auth_headers):
    headers = auth_headers("admin")
    catalog = client.get("/api/v1/reports", headers=headers)
    assert catalog.status_code == 200
    assert len(catalog.json()["reports"]) == 6

    for rtype in ("production", "machines", "inventory", "quality", "workforce", "maintenance"):
        prev = client.get(f"/api/v1/reports/{rtype}", headers=headers)
        assert prev.status_code == 200
        assert "headers" in prev.json()

        csv_res = client.get(f"/api/v1/reports/{rtype}/export/csv", headers=headers)
        assert csv_res.status_code == 200
        assert "text/csv" in csv_res.headers["content-type"]

        pdf_res = client.get(f"/api/v1/reports/{rtype}/export/pdf", headers=headers)
        assert pdf_res.status_code == 200
        assert pdf_res.content.startswith(b"%PDF")


def test_notifications_and_backup_restore(client, auth_headers):
    headers = auth_headers("admin")
    scan = client.post("/api/v1/notifications/evaluate", headers=headers)
    assert scan.status_code == 200

    notifs = client.get("/api/v1/notifications", headers=headers).json()
    assert len(notifs) >= 1
    nid = notifs[0]["id"]
    assert client.patch(f"/api/v1/notifications/{nid}/read", headers=headers).json()["is_read"] is True

    prefs = client.put("/api/v1/notifications/preferences", headers=headers, json={"low_inventory_enabled": True})
    assert prefs.status_code == 200

    nsum = client.get("/api/v1/notifications/summary", headers=headers)
    assert nsum.status_code == 200
    assert nsum.json()["total"] >= 1

    bkp = client.post("/api/v1/admin/backups?label=pytest", headers=headers)
    assert bkp.status_code == 201
    fname = bkp.json()["filename"]

    rest = client.post(f"/api/v1/admin/backups/{fname}/restore", headers=headers)
    assert rest.status_code == 200
    assert rest.json()["filename"] == fname
