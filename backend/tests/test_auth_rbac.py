"""Authentication, JWT refresh, RBAC authorization, and Admin API tests."""


def test_login_success_and_invalid_credentials(client):
    ok = client.post("/api/v1/auth/login", json={"username": "admin", "password": "FactoryMind@2026"})
    assert ok.status_code == 200
    body = ok.json()
    assert "access_token" in body
    assert "refresh_token" in body
    assert body["user"]["role_name"] == "super_admin"

    bad = client.post("/api/v1/auth/login", json={"username": "admin", "password": "wrong-password"})
    assert bad.status_code == 401


def test_register_refresh_and_me(client):
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "username": "new_operator",
            "email": "new_op@factorymind.io",
            "full_name": "New Operator",
            "password": "SecurePassword123!",
        },
    )
    assert reg.status_code == 201
    assert reg.json()["role_name"] == "employee"

    login = client.post("/api/v1/auth/login", json={"username": "new_operator", "password": "SecurePassword123!"})
    assert login.status_code == 200
    tokens = login.json()

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tokens['access_token']}"})
    assert me.status_code == 200
    assert me.json()["username"] == "new_operator"

    ref = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert ref.status_code == 200
    assert "access_token" in ref.json()


def test_rbac_enforcement_across_roles(client, auth_headers):
    op_headers = auth_headers("operator")
    prod_headers = auth_headers("prod_mgr")
    admin_headers = auth_headers("admin")

    # Operator cannot read admin users or create production orders
    assert client.get("/api/v1/admin/users", headers=op_headers).status_code == 403
    assert (
        client.post(
            "/api/v1/production/products",
            headers=op_headers,
            json={"sku": "DENIED-1", "name": "Denied", "category": "Test"},
        ).status_code
        == 403
    )

    # Production manager can create product but cannot access admin users
    ok = client.post(
        "/api/v1/production/products",
        headers=prod_headers,
        json={"sku": "PRD-RBAC-1", "name": "RBAC Gear", "category": "Transmission"},
    )
    assert ok.status_code == 201
    assert client.get("/api/v1/admin/users", headers=prod_headers).status_code == 403

    # Super admin can list users, roles, permissions, configs, and audit logs
    assert client.get("/api/v1/admin/users", headers=admin_headers).status_code == 200
    assert client.get("/api/v1/admin/roles", headers=admin_headers).status_code == 200
    assert client.get("/api/v1/admin/permissions", headers=admin_headers).status_code == 200
    assert client.get("/api/v1/admin/audit-logs", headers=admin_headers).status_code == 200
    assert client.get("/api/v1/admin/configs", headers=admin_headers).status_code == 200

    perms = client.get("/api/v1/auth/permissions", headers=admin_headers)
    assert perms.status_code == 200
    assert perms.json()["is_super_admin"] is True
    assert "admin:write" in perms.json()["permissions"]

    op_perms = client.get("/api/v1/auth/permissions", headers=op_headers)
    assert op_perms.status_code == 200
    assert op_perms.json()["is_super_admin"] is False
    assert op_perms.json()["permissions"] == []


def test_admin_user_and_config_management(client, auth_headers):
    headers = auth_headers("admin")
    roles = client.get("/api/v1/admin/roles", headers=headers).json()
    emp_role = next(r for r in roles if r["name"] == "employee")

    created = client.post(
        "/api/v1/admin/users",
        headers=headers,
        json={
            "username": "qa_analyst_1",
            "email": "qa1@factorymind.io",
            "full_name": "QA Analyst",
            "password": "StrongPassword!1",
            "role_id": emp_role["id"],
        },
    )
    assert created.status_code == 201
    uid = created.json()["id"]

    updated = client.patch(f"/api/v1/admin/users/{uid}", headers=headers, json={"full_name": "QA Lead"})
    assert updated.status_code == 200
    assert updated.json()["full_name"] == "QA Lead"

    cfg = client.put("/api/v1/admin/configs/oee.target_pct", headers=headers, json={"value": "87.5"})
    assert cfg.status_code == 200
    assert cfg.json()["value"] == "87.5"

    asum = client.get("/api/v1/admin/audit-logs/summary", headers=headers)
    assert asum.status_code == 200
    assert asum.json()["total_events"] >= 1
