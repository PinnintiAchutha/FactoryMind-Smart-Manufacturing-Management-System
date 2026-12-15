"""Tests for QMS statistical sampling plans (AQL) and sample size calculator."""


def test_quality_sampling_plans_and_aql_calculator(client, auth_headers):
    headers = auth_headers("admin")

    cr = client.post(
        "/api/v1/quality/sampling-plans",
        headers=headers,
        json={
            "plan_code": "AQL-AUTO-15",
            "product_category": "Automotive Precision",
            "inspection_level": "Level-II",
            "aql_limit_pct": 1.5,
            "sample_ratio_pct": 8.0,
            "min_sample_size": 15,
            "notes": "ISO 2859-1 standard",
        },
    )
    assert cr.status_code == 201
    assert cr.json()["plan_code"] == "AQL-AUTO-15"

    dup = client.post(
        "/api/v1/quality/sampling-plans",
        headers=headers,
        json={"plan_code": "AQL-AUTO-15", "product_category": "Automotive Precision"},
    )
    assert dup.status_code == 409

    plans = client.get("/api/v1/quality/sampling-plans?active_only=true", headers=headers)
    assert plans.status_code == 200
    assert any(p["plan_code"] == "AQL-AUTO-15" for p in plans.json())

    calc = client.get(
        "/api/v1/quality/sampling-plans/calculate?lot_size=1000&aql_pct=1.5&sample_ratio_pct=8.0&min_sample_size=15",
        headers=headers,
    )
    assert calc.status_code == 200
    body = calc.json()
    assert body["recommended_sample_size"] == 80
    assert body["accept_number"] == 1
    assert body["reject_number"] == 2
