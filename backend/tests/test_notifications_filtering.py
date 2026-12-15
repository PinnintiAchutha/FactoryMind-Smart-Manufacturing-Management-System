"""Tests for notification severity filtering and alert dismissal."""


def test_notification_severity_filter_and_delete(client, auth_headers):
    headers = auth_headers("admin")

    # Trigger alert evaluation so alerts exist
    client.post("/api/v1/notifications/evaluate", headers=headers)

    all_items = client.get("/api/v1/notifications", headers=headers)
    assert all_items.status_code == 200
    rows = all_items.json()

    # Filter by severity
    sev = rows[0]["severity"] if rows else "warning"
    filtered = client.get(f"/api/v1/notifications?severity={sev}", headers=headers)
    assert filtered.status_code == 200
    assert all(n["severity"] == sev for n in filtered.json())

    # Dismiss one notification if present
    if rows:
        nid = rows[-1]["id"]
        del_res = client.delete(f"/api/v1/notifications/{nid}", headers=headers)
        assert del_res.status_code == 200
        assert client.delete(f"/api/v1/notifications/{nid}", headers=headers).status_code == 404
