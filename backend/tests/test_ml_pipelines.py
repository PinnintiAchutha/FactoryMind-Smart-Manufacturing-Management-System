"""Tests for all 6 local Scikit-learn ML pipelines and prediction APIs."""


def test_ml_models_trained_with_validated_metrics(client, auth_headers):
    headers = auth_headers("maint_eng")
    models = client.get("/api/v1/ml/models", headers=headers)
    assert models.status_code == 200
    items = models.json()
    assert len(items) == 6

    by_key = {m["model_key"]: m for m in items}
    assert by_key["machine_failure"]["validation_metrics"]["accuracy"] >= 0.75
    assert by_key["demand_forecast"]["validation_metrics"]["r2_score"] >= 0.70
    assert by_key["inventory_requirement"]["validation_metrics"]["r2_score"] >= 0.80
    assert by_key["defect_classification"]["validation_metrics"]["accuracy"] >= 0.80
    assert by_key["efficiency_prediction"]["validation_metrics"]["r2_score"] >= 0.80
    assert by_key["anomaly_detection"]["validation_metrics"]["accuracy"] >= 0.85


def test_all_six_prediction_endpoints_and_retrain(client, auth_headers):
    headers = auth_headers("admin")

    # 1. Machine failure prediction (also updates machine risk if machine_id passed)
    machines = client.get("/api/v1/machines", headers=headers).json()
    fail_res = client.post(
        "/api/v1/ml/predict/machine-failure",
        headers=headers,
        json={
            "machine_id": machines[0]["id"],
            "temperature_c": 99.0,
            "vibration_mm_s": 8.2,
            "pressure_bar": 9.8,
            "rpm": 1400,
            "power_kw": 29.0,
            "operating_hours": 8200,
            "days_since_maintenance": 110,
        },
    )
    assert fail_res.status_code == 200
    assert fail_res.json()["prediction"]["risk_level"] in ("high", "critical")

    # 2. Demand forecasting
    dem_res = client.post(
        "/api/v1/ml/predict/demand",
        headers=headers,
        json={
            "month": 11,
            "day_of_week": 2,
            "promo_active": 1,
            "unit_price": 120.0,
            "lag_7d_units": 500.0,
            "lag_30d_avg_units": 460.0,
            "backlog_units": 240.0,
        },
    )
    assert dem_res.status_code == 200
    assert dem_res.json()["prediction"]["forecasted_demand_units"] > 0

    # 3. Inventory requirement forecasting
    inv_res = client.post(
        "/api/v1/ml/predict/inventory",
        headers=headers,
        json={
            "current_stock": 200.0,
            "daily_production_rate": 350.0,
            "material_per_unit": 1.5,
            "lead_time_days": 8,
            "safety_stock": 150.0,
            "supplier_reliability": 92.0,
        },
    )
    assert inv_res.status_code == 200
    assert inv_res.json()["prediction"]["recommended_reorder_qty"] > 0

    # 4. Defect classification
    def_res = client.post(
        "/api/v1/ml/predict/defect",
        headers=headers,
        json={
            "temperature_c": 88.0,
            "vibration_mm_s": 6.5,
            "cycle_time_sec": 135.0,
            "material_thickness_mm": 4.2,
            "operator_experience_yrs": 4.0,
            "line_speed_pct": 95.0,
        },
    )
    assert def_res.status_code == 200
    assert def_res.json()["prediction"]["predicted_defect_class"] in ("none", "dimensional", "surface", "structural")

    # 5. Efficiency prediction
    eff_res = client.post(
        "/api/v1/ml/predict/efficiency",
        headers=headers,
        json={
            "planned_runtime_min": 480.0,
            "downtime_min": 20.0,
            "ideal_cycle_sec": 45.0,
            "units_produced": 580,
            "defective_units": 6,
            "shift_workers": 12,
            "machine_health_score": 93.0,
        },
    )
    assert eff_res.status_code == 200
    assert 0.0 <= eff_res.json()["prediction"]["predicted_oee_pct"] <= 100.0

    # 6. Anomaly detection
    anom_res = client.post(
        "/api/v1/ml/predict/anomaly",
        headers=headers,
        json={
            "temperature_c": 106.0,
            "vibration_mm_s": 9.8,
            "pressure_bar": 11.5,
            "rpm": 2200.0,
            "power_kw": 37.0,
        },
    )
    assert anom_res.status_code == 200
    assert anom_res.json()["prediction"]["is_anomaly"] is True

    # Operational insights & retraining
    ins = client.get("/api/v1/ml/insights", headers=headers)
    assert ins.status_code == 200
    assert len(ins.json()["recommendations"]) >= 1

    retrain = client.post("/api/v1/ml/train", headers=headers)
    assert retrain.status_code == 200
    assert len(retrain.json()) == 6

    feat = client.get("/api/v1/ml/models/machine_failure/features", headers=headers)
    assert feat.status_code == 200
    assert feat.json()["has_native_importance"] is True
    assert len(feat.json()["features"]) == 7
    assert client.get("/api/v1/ml/models/unknown_model/features", headers=headers).status_code == 404
