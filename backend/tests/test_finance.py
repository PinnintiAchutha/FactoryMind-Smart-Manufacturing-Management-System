"""Tests for Financial Management, Cost Centers, Budgets, and Profitability APIs."""


def test_finance_cost_centers_entries_budgets_and_profitability(client, auth_headers):
    headers = auth_headers("admin")

    ccs = client.get("/api/v1/finance/cost-centers", headers=headers)
    assert ccs.status_code == 200
    assert len(ccs.json()) >= 2

    factories = client.get("/api/v1/organizations/factories", headers=headers).json()
    new_cc = client.post(
        "/api/v1/finance/cost-centers",
        headers=headers,
        json={
            "code": "CC-TST-99",
            "name": "Test Metrology Lab",
            "factory_id": factories[0]["id"],
            "monthly_budget_usd": 22000.0,
            "manager_name": "Finance QA",
        },
    )
    assert new_cc.status_code == 201
    cc_id = new_cc.json()["id"]

    # Duplicate code returns 409
    dup_cc = client.post(
        "/api/v1/finance/cost-centers",
        headers=headers,
        json={"code": "CC-TST-99", "name": "Dup", "factory_id": factories[0]["id"]},
    )
    assert dup_cc.status_code == 409

    budget = client.post(
        "/api/v1/finance/budgets",
        headers=headers,
        json={
            "fiscal_period": "2026-12",
            "cost_center_id": cc_id,
            "category": "overhead",
            "allocated_usd": 5000.0,
            "notes": "CMM calibration budget",
        },
    )
    assert budget.status_code == 201

    entry = client.post(
        "/api/v1/finance/entries",
        headers=headers,
        json={
            "cost_center_id": cc_id,
            "category": "overhead",
            "amount_usd": 1850.0,
            "description": "Laser tracker probe calibration",
            "reference_code": "FIN-TST-1",
        },
    )
    assert entry.status_code == 201

    entries = client.get(f"/api/v1/finance/entries?cost_center_id={cc_id}", headers=headers)
    assert entries.status_code == 200
    assert len(entries.json()) == 1

    budgets = client.get("/api/v1/finance/budgets?fiscal_period=2026-12", headers=headers)
    assert budgets.status_code == 200
    assert len(budgets.json()) >= 1

    summary = client.get("/api/v1/finance/summary", headers=headers)
    assert summary.status_code == 200
    body = summary.json()
    assert body["recognized_revenue_usd"] > 0
    assert body["total_operating_cost_usd"] > 0
    assert len(body["budget_variance"]) >= 1

    prof = client.get("/api/v1/finance/profitability", headers=headers)
    assert prof.status_code == 200
    assert len(prof.json()["items"]) >= 1

    alerts = client.get("/api/v1/finance/budgets/alerts?threshold_pct=80", headers=headers)
    assert alerts.status_code == 200
    assert alerts.json()["alert_count"] >= 1
