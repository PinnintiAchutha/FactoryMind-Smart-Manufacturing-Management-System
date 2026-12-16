"""Tests for cost center monthly budget utilization and category breakdown endpoint."""


def test_cost_center_utilization_breakdown(client, auth_headers):
    headers = auth_headers("admin")
    ccs = client.get("/api/v1/finance/cost-centers", headers=headers).json()
    assert len(ccs) >= 1
    cc_id = ccs[0]["id"]

    res = client.get(f"/api/v1/finance/cost-centers/{cc_id}/utilization", headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert body["cost_center_id"] == cc_id
    assert "utilization_pct" in body
    assert "spend_by_category" in body

    assert client.get("/api/v1/finance/cost-centers/999999/utilization", headers=headers).status_code == 404
