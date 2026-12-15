"""Tests for Quality Statistical Process Control (SPC) and Pareto analytics."""


def test_quality_spc_control_limits_and_pareto(client, auth_headers):
    headers = auth_headers("qc_mgr")
    res = client.get("/api/v1/quality/spc", headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert body["sample_count"] >= 2
    assert 0.0 <= body["lcl_pct"] <= body["mean_score_pct"] <= body["ucl_pct"] <= 100.0
    assert isinstance(body["control_series"], list)
    assert isinstance(body["pareto_defects"], list)


def test_defect_root_cause_breakdown(client, auth_headers):
    headers = auth_headers("qc_mgr")
    res = client.get("/api/v1/quality/defects/root-causes", headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert body["total_defect_records"] >= 1
    assert body["total_defective_units"] >= 1
    assert isinstance(body["by_severity"], dict)
    assert isinstance(body["by_disposition"], dict)
