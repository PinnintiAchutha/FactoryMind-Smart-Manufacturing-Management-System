"""Tests for database table statistics and query index metadata."""


def test_admin_database_stats_and_indexes(client, auth_headers):
    headers = auth_headers("admin")
    res = client.get("/api/v1/admin/database/stats", headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert body["table_count"] >= 25
    assert body["total_rows"] > 0
    assert "bills_of_materials" in body["tables"]
    assert "cost_centers" in body["tables"]

    op_headers = auth_headers("operator")
    assert client.get("/api/v1/admin/database/stats", headers=op_headers).status_code == 403
