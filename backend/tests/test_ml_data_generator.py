"""Dataset schema, invariant, and reproducibility tests for ML data generation."""

from pathlib import Path

import pandas as pd

from app.ml.data_generator import generate_manufacturing_datasets


EXPECTED_SCHEMAS = {
    "machine_failure": (
        1500,
        [
            "temperature_c",
            "vibration_mm_s",
            "pressure_bar",
            "rpm",
            "power_kw",
            "operating_hours",
            "days_since_maintenance",
            "failure_label",
        ],
    ),
    "demand_forecast": (
        1200,
        [
            "month",
            "day_of_week",
            "promo_active",
            "unit_price",
            "lag_7d_units",
            "lag_30d_avg_units",
            "backlog_units",
            "demand_units",
        ],
    ),
    "inventory_requirement": (
        1200,
        [
            "current_stock",
            "daily_production_rate",
            "material_per_unit",
            "lead_time_days",
            "safety_stock",
            "supplier_reliability",
            "recommended_reorder_qty",
        ],
    ),
    "defect_classification": (
        1500,
        [
            "temperature_c",
            "vibration_mm_s",
            "cycle_time_sec",
            "material_thickness_mm",
            "operator_experience_yrs",
            "line_speed_pct",
            "defect_class",
        ],
    ),
    "efficiency_prediction": (
        1200,
        [
            "planned_runtime_min",
            "downtime_min",
            "ideal_cycle_sec",
            "units_produced",
            "defective_units",
            "shift_workers",
            "machine_health_score",
            "oee_pct",
        ],
    ),
    "anomaly_detection": (
        1500,
        [
            "temperature_c",
            "vibration_mm_s",
            "pressure_bar",
            "rpm",
            "power_kw",
            "is_injected_anomaly",
        ],
    ),
}


def test_generated_datasets_schemas_bounds_and_class_balance(tmp_path: Path):
    paths = generate_manufacturing_datasets(str(tmp_path), seed=42)
    assert set(paths.keys()) == set(EXPECTED_SCHEMAS.keys())

    for key, (expected_rows, expected_cols) in EXPECTED_SCHEMAS.items():
        csv_path = paths[key]
        assert csv_path.exists()
        df = pd.read_csv(csv_path)
        assert len(df) == expected_rows
        assert list(df.columns) == expected_cols
        assert not df.isna().any().any(), f"Dataset {key} contains NaN values"

    df_fail = pd.read_csv(paths["machine_failure"])
    assert set(df_fail["failure_label"].unique()).issubset({0, 1})
    assert 0.05 < df_fail["failure_label"].mean() < 0.95

    df_demand = pd.read_csv(paths["demand_forecast"])
    assert (df_demand["demand_units"] >= 80.0).all()
    assert (df_demand["demand_units"] <= 1400.0).all()

    df_inv = pd.read_csv(paths["inventory_requirement"])
    assert (df_inv["recommended_reorder_qty"] >= 0.0).all()

    df_defect = pd.read_csv(paths["defect_classification"])
    assert {"none", "dimensional", "surface", "structural"}.issubset(set(df_defect["defect_class"].unique()))

    df_eff = pd.read_csv(paths["efficiency_prediction"])
    assert (df_eff["oee_pct"] >= 35.0).all()
    assert (df_eff["oee_pct"] <= 99.5).all()
    assert (df_eff["defective_units"] <= df_eff["units_produced"]).all()

    df_anom = pd.read_csv(paths["anomaly_detection"])
    assert int((df_anom["is_injected_anomaly"] == 1).sum()) == 100
    assert int((df_anom["is_injected_anomaly"] == 0).sum()) == 1400


def test_dataset_generation_is_deterministic_for_fixed_seed(tmp_path: Path):
    dir_a = tmp_path / "run_a"
    dir_b = tmp_path / "run_b"
    dir_c = tmp_path / "run_c"

    paths_a = generate_manufacturing_datasets(str(dir_a), seed=99)
    paths_b = generate_manufacturing_datasets(str(dir_b), seed=99)
    paths_c = generate_manufacturing_datasets(str(dir_c), seed=100)

    for key in EXPECTED_SCHEMAS:
        assert paths_a[key].read_text(encoding="utf-8") == paths_b[key].read_text(encoding="utf-8")

    df_a = pd.read_csv(paths_a["machine_failure"])
    df_c = pd.read_csv(paths_c["machine_failure"])
    assert not df_a.equals(df_c)
