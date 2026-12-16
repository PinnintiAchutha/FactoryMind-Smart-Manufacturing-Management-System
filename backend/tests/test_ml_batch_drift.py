"""Tests for ML fleet batch failure scoring and live telemetry distribution drift monitoring."""


def test_ml_fleet_batch_scoring_and_drift_report(client, auth_headers):
    headers = auth_headers("admin")

    batch_res = client.post("/api/v1/ml/predict/batch-machine-failure", headers=headers)
    assert batch_res.status_code == 200
    body = batch_res.json()
    assert body["model_key"] == "machine_failure"
    assert body["machines_scored"] >= 1
    assert len(body["predictions"]) == body["machines_scored"]
    assert 0.0 <= body["predictions"][0]["failure_probability"] <= 1.0

    drift_res = client.get("/api/v1/ml/drift", headers=headers)
    assert drift_res.status_code == 200
    drift = drift_res.json()
    assert drift["overall_status"] in ("stable", "drift_detected")
    assert len(drift["features"]) == 5
    assert all("z_shift" in f for f in drift["features"])
