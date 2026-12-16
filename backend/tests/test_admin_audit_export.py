"""Tests for security response headers and Admin audit log CSV export."""


def test_security_headers_and_audit_csv_export(client, auth_headers):
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "username": "audit_export_emp",
            "email": "audit_emp@factorymind.io",
            "full_name": "Audit Export Employee",
            "password": "SecurePassword123!",
        },
    )
    assert reg.status_code == 201
    emp_headers = auth_headers("audit_export_emp", "SecurePassword123!")
    admin_headers = auth_headers("admin")

    health = client.get("/health")
    assert health.status_code == 200
    assert health.headers.get("X-Content-Type-Options") == "nosniff"
    assert health.headers.get("X-Frame-Options") == "DENY"
    assert health.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"

    denied = client.get("/api/v1/admin/audit-logs/export/csv", headers=emp_headers)
    assert denied.status_code == 403

    csv_res = client.get("/api/v1/admin/audit-logs/export/csv?limit=50", headers=admin_headers)
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers.get("content-type", "")
    lines = csv_res.text.strip().splitlines()
    assert len(lines) >= 1
    assert lines[0].startswith("id,created_at,username,action,entity_type")
