"""Tests for single-user account inspection endpoint and RBAC guard."""


def test_admin_user_detail_and_rbac_guard(client, auth_headers):
    admin_headers = auth_headers("admin")

    res = client.get("/api/v1/admin/users/1", headers=admin_headers)
    assert res.status_code == 200
    body = res.json()
    assert body["id"] == 1
    assert body["username"] == "admin"
    assert isinstance(body["permissions"], list)

    missing = client.get("/api/v1/admin/users/999999", headers=admin_headers)
    assert missing.status_code == 404

    client.post(
        "/api/v1/auth/register",
        json={
            "username": "user_detail_emp",
            "email": "user_detail_emp@factorymind.io",
            "full_name": "Detail Check Emp",
            "password": "SecurePassword123!",
        },
    )
    emp_headers = auth_headers("user_detail_emp", "SecurePassword123!")
    denied = client.get("/api/v1/admin/users/1", headers=emp_headers)
    assert denied.status_code == 403
