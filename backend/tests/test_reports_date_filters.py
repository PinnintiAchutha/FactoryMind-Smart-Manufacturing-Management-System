"""Comprehensive parameterized tests for Reports JSON preview, CSV/PDF exports, date filters, and invalid types."""

from datetime import datetime, timedelta, timezone

import pytest

REPORT_TYPES = ["production", "machines", "inventory", "quality", "workforce", "maintenance"]


@pytest.mark.parametrize("report_type", REPORT_TYPES)
def test_report_preview_csv_and_pdf_exports(client, auth_headers, report_type):
    headers = auth_headers("admin")

    preview = client.get(f"/api/v1/reports/{report_type}", headers=headers)
    assert preview.status_code == 200
    body = preview.json()
    assert isinstance(body["title"], str) and len(body["title"]) > 0
    assert isinstance(body["headers"], list) and len(body["headers"]) >= 1
    assert isinstance(body["rows"], list)
    assert body["row_count"] == len(body["rows"])

    csv_res = client.get(f"/api/v1/reports/{report_type}/export/csv", headers=headers)
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    assert f"factorymind_{report_type}_report.csv" in csv_res.headers["content-disposition"]

    pdf_res = client.get(f"/api/v1/reports/{report_type}/export/pdf", headers=headers)
    assert pdf_res.status_code == 200
    assert "application/pdf" in pdf_res.headers["content-type"]
    assert pdf_res.content.startswith(b"%PDF")


def test_report_date_range_filtering_and_invalid_type(client, auth_headers):
    headers = auth_headers("admin")

    catalog = client.get("/api/v1/reports", headers=headers)
    assert catalog.status_code == 200
    assert len(catalog.json()["reports"]) == 6

    future_start = (datetime.now(timezone.utc) + timedelta(days=365)).isoformat()
    future_end = (datetime.now(timezone.utc) + timedelta(days=370)).isoformat()
    filtered = client.get(
        "/api/v1/reports/production",
        params={"start_date": future_start, "end_date": future_end, "factory_id": 1},
        headers=headers,
    )
    assert filtered.status_code == 200
    assert isinstance(filtered.json()["rows"], list)

    for suffix in ["", "/export/csv", "/export/pdf"]:
        bad = client.get(f"/api/v1/reports/nonexistent_module{suffix}", headers=headers)
        assert bad.status_code == 400
