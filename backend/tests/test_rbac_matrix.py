"""Role-based access control (RBAC) authorization matrix tests across API modules."""

import pytest


@pytest.mark.parametrize(
    "method,path,payload",
    [
        ("GET", "/api/v1/admin/users", None),
        ("GET", "/api/v1/admin/database/stats", None),
        ("POST", "/api/v1/production/products", {"sku": "X1", "name": "X", "category": "C"}),
        ("POST", "/api/v1/inventory/materials", {"sku": "M1", "name": "M", "category": "C", "unit": "kg", "unit_cost": 1.0}),
        ("POST", "/api/v1/quality/sampling-plans", {"plan_code": "P1", "product_category": "C"}),
        ("POST", "/api/v1/maintenance/spare-parts", {"part_number": "SP1", "name": "Bolt"}),
        ("POST", "/api/v1/finance/cost-centers", {"code": "CCX", "name": "X", "factory_id": 1}),
        ("POST", "/api/v1/ml/train", None),
    ],
)
def test_employee_cannot_invoke_privileged_endpoints(client, auth_headers, method, path, payload):
    client.post(
        "/api/v1/auth/register",
        json={
            "username": "rbac_emp_check",
            "email": "rbac_emp_check@factorymind.io",
            "full_name": "RBAC Employee",
            "password": "SecurePassword123!",
        },
    )
    emp_headers = auth_headers("rbac_emp_check", "SecurePassword123!")

    # Unauthenticated fails with 401/403
    unauth = client.request(method, path, json=payload)
    assert unauth.status_code in (401, 403)

    # Low-privilege employee receives 403 Forbidden
    res = client.request(method, path, headers=emp_headers, json=payload)
    assert res.status_code == 403, f"Expected 403 for {method} {path}, got {res.status_code}: {res.text}"
