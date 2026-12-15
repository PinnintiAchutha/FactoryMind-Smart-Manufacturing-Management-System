"""Tests for single quality inspection detail lookup and 404 handling."""


def test_get_quality_inspection_detail(client, auth_headers):
    headers = auth_headers("admin")
    rows = client.get("/api/v1/quality/inspections", headers=headers).json()
    assert len(rows) >= 1
    ins_id = rows[0]["id"]

    ok = client.get(f"/api/v1/quality/inspections/{ins_id}", headers=headers)
    assert ok.status_code == 200
    assert ok.json()["id"] == ins_id

    missing = client.get("/api/v1/quality/inspections/999999", headers=headers)
    assert missing.status_code == 404
