"""ML model training orchestrator, artifact loader, and inference service."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import joblib
import pandas as pd
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.ml.data_generator import generate_manufacturing_datasets
from app.ml.pipelines import (
    TrainedArtifact,
    train_anomaly_detection_model,
    train_defect_classification_model,
    train_demand_forecast_model,
    train_efficiency_prediction_model,
    train_inventory_requirement_model,
    train_machine_failure_model,
)
from app.models.intelligence import MLModelRecord

_CACHE: Dict[str, dict] = {}


def train_all_models(db: Session) -> List[MLModelRecord]:
    """Generate local datasets, train all 6 Scikit-learn pipelines, persist joblib & DB metadata."""
    settings = get_settings()
    settings.ensure_directories()
    datasets = generate_manufacturing_datasets(settings.DATA_DIR)
    artifacts_dir = Path(settings.ML_MODELS_DIR)

    trainers = [
        ("machine_failure", train_machine_failure_model),
        ("demand_forecast", train_demand_forecast_model),
        ("inventory_requirement", train_inventory_requirement_model),
        ("defect_classification", train_defect_classification_model),
        ("efficiency_prediction", train_efficiency_prediction_model),
        ("anomaly_detection", train_anomaly_detection_model),
    ]

    records: List[MLModelRecord] = []
    for key, fn in trainers:
        artifact: TrainedArtifact = fn(datasets[key], artifacts_dir)
        _CACHE.pop(key, None)

        rec = db.query(MLModelRecord).filter(MLModelRecord.model_key == key).first()
        if not rec:
            rec = MLModelRecord(
                model_key=artifact.model_key,
                display_name=artifact.display_name,
                algorithm=artifact.algorithm,
                task_type=artifact.task_type,
                version="1.0.0",
                artifact_path=str(artifact.artifact_path),
                training_rows=artifact.training_rows,
                validation_metrics=artifact.validation_metrics,
                feature_names=artifact.feature_names,
                trained_at=datetime.now(timezone.utc),
                is_active=True,
            )
            db.add(rec)
        else:
            rec.algorithm = artifact.algorithm
            rec.artifact_path = str(artifact.artifact_path)
            rec.training_rows = artifact.training_rows
            rec.validation_metrics = artifact.validation_metrics
            rec.feature_names = artifact.feature_names
            rec.trained_at = datetime.now(timezone.utc)
        records.append(rec)

    db.commit()
    for r in records:
        db.refresh(r)
    return records


def load_model_bundle(model_key: str, db: Session) -> dict:
    """Load persisted joblib model bundle, training automatically if not yet built."""
    if model_key in _CACHE:
        return _CACHE[model_key]

    rec = db.query(MLModelRecord).filter(MLModelRecord.model_key == model_key).first()
    if not rec or not Path(rec.artifact_path).exists():
        train_all_models(db)
        rec = db.query(MLModelRecord).filter(MLModelRecord.model_key == model_key).first()

    bundle = joblib.load(rec.artifact_path)
    _CACHE[model_key] = bundle
    return bundle


def predict_with_model(model_key: str, inputs: Dict[str, Any], db: Session) -> Dict[str, Any]:
    """Run deterministic inference on a loaded Scikit-learn pipeline and return result + validated metrics."""
    bundle = load_model_bundle(model_key, db)
    features: List[str] = bundle["features"]
    pipe = bundle["pipeline"]
    df = pd.DataFrame([{f: inputs[f] for f in features}])

    response: Dict[str, Any] = {
        "model_key": model_key,
        "prediction_source": "local_sklearn_inference",
        "validated_test_metrics": bundle["metrics"],
    }

    if model_key == "machine_failure":
        prob = float(pipe.predict_proba(df)[0][1])
        pred = int(pipe.predict(df)[0])
        risk = "critical" if prob >= 0.75 else ("high" if prob >= 0.5 else ("medium" if prob >= 0.25 else "low"))
        response["prediction"] = {
            "will_fail": bool(pred),
            "failure_probability": round(prob, 4),
            "risk_level": risk,
            "estimated_health_score": round(max(10.0, (1.0 - prob) * 100.0), 1),
            "recommendation": (
                "Schedule immediate preventive maintenance and bearing/thermal inspection."
                if risk in ("high", "critical")
                else "Continue normal operation and standard sensor monitoring."
            ),
        }
    elif model_key == "demand_forecast":
        val = float(pipe.predict(df)[0])
        response["prediction"] = {
            "forecasted_demand_units": round(max(0.0, val), 1),
            "confidence_band_low": round(max(0.0, val - bundle["metrics"]["mae"]), 1),
            "confidence_band_high": round(val + bundle["metrics"]["mae"], 1),
        }
    elif model_key == "inventory_requirement":
        qty = float(pipe.predict(df)[0])
        daily_use = max(inputs["daily_production_rate"] * inputs["material_per_unit"], 0.1)
        days_cover = inputs["current_stock"] / daily_use
        response["prediction"] = {
            "recommended_reorder_qty": round(max(0.0, qty), 1),
            "estimated_days_of_cover": round(days_cover, 1),
            "reorder_urgency": "immediate" if days_cover <= inputs["lead_time_days"] else "normal",
        }
    elif model_key == "defect_classification":
        cls = str(pipe.predict(df)[0])
        probs = pipe.predict_proba(df)[0]
        classes = list(pipe.named_steps["clf"].classes_)
        prob_map = {str(c): round(float(p), 4) for c, p in zip(classes, probs)}
        response["prediction"] = {
            "predicted_defect_class": cls,
            "class_probabilities": prob_map,
            "requires_line_adjustment": cls != "none",
        }
    elif model_key == "efficiency_prediction":
        oee = float(pipe.predict(df)[0])
        response["prediction"] = {
            "predicted_oee_pct": round(min(100.0, max(0.0, oee)), 2),
            "efficiency_tier": "world_class" if oee >= 85.0 else ("competitive" if oee >= 72.0 else "needs_improvement"),
        }
    elif model_key == "anomaly_detection":
        raw = int(pipe.predict(df)[0])
        score = float(pipe.decision_function(df)[0])
        response["prediction"] = {
            "is_anomaly": raw == -1,
            "anomaly_score": round(score, 4),
            "status": "anomalous" if raw == -1 else "normal",
        }

    return response


def get_model_feature_importance(model_key: str, db: Session) -> Dict[str, Any]:
    """Return sorted feature importance scores for a trained Scikit-learn model."""
    bundle = load_model_bundle(model_key, db)
    features: List[str] = bundle["features"]
    pipe = bundle["pipeline"]

    estimator = pipe.named_steps.get("clf") or pipe.named_steps.get("reg") or pipe.steps[-1][1]
    if hasattr(estimator, "feature_importances_"):
        raw_weights = [float(v) for v in estimator.feature_importances_]
    else:
        raw_weights = [1.0 / len(features) for _ in features]

    ranked = sorted(
        [{"feature": f, "importance": round(w, 4)} for f, w in zip(features, raw_weights)],
        key=lambda item: -item["importance"],
    )
    return {
        "model_key": model_key,
        "feature_count": len(features),
        "has_native_importance": hasattr(estimator, "feature_importances_"),
        "features": ranked,
        "validated_test_metrics": bundle["metrics"],
    }


def predict_fleet_machine_failures(db: Session) -> Dict[str, Any]:
    """Score every factory machine using its latest sensor reading and maintenance age."""
    from app.models.machines import Machine, MachineSensorReading

    machines = db.query(Machine).order_by(Machine.id.asc()).all()
    now = datetime.now(timezone.utc)
    predictions = []
    for m in machines:
        latest = (
            db.query(MachineSensorReading)
            .filter(MachineSensorReading.machine_id == m.id)
            .order_by(MachineSensorReading.recorded_at.desc())
            .first()
        )
        if m.last_maintenance_at:
            lm = (
                m.last_maintenance_at.replace(tzinfo=timezone.utc)
                if m.last_maintenance_at.tzinfo is None
                else m.last_maintenance_at
            )
            days_maint = max(1.0, (now - lm).total_seconds() / 86400.0)
        else:
            days_maint = 45.0

        inputs = {
            "temperature_c": latest.temperature_c if latest else 72.0,
            "vibration_mm_s": latest.vibration_mm_s if latest else 2.5,
            "pressure_bar": latest.pressure_bar if latest else 6.4,
            "rpm": latest.rpm if latest else 1480.0,
            "power_kw": latest.power_kw if latest else 18.0,
            "operating_hours": m.operating_hours,
            "days_since_maintenance": round(days_maint, 1),
        }
        res = predict_with_model("machine_failure", inputs, db)
        pred = res["prediction"]
        predictions.append(
            {
                "machine_id": m.id,
                "machine_code": m.machine_code,
                "machine_name": m.name,
                "failure_probability": pred["failure_probability"],
                "risk_level": pred["risk_level"],
                "estimated_health_score": pred["estimated_health_score"],
            }
        )
    predictions.sort(key=lambda p: -p["failure_probability"])
    return {
        "model_key": "machine_failure",
        "machines_scored": len(predictions),
        "high_risk_count": sum(1 for p in predictions if p["risk_level"] in ("high", "critical")),
        "predictions": predictions,
    }


def compute_sensor_drift_report(db: Session) -> Dict[str, Any]:
    """Compare live IoT sensor readings against baseline training distributions."""
    from app.models.machines import MachineSensorReading

    settings = get_settings()
    csv_path = Path(settings.DATA_DIR) / "machine_failure_dataset.csv"
    if not csv_path.exists():
        generate_manufacturing_datasets(settings.DATA_DIR)
    train_df = pd.read_csv(csv_path)

    readings = db.query(MachineSensorReading).all()
    sensor_cols = ["temperature_c", "vibration_mm_s", "pressure_bar", "rpm", "power_kw"]
    drift_features = []
    alerts = 0

    for col in sensor_cols:
        base_mean = float(train_df[col].mean())
        base_std = max(float(train_df[col].std()), 1e-4)
        live_vals = [float(getattr(r, col)) for r in readings]
        live_mean = sum(live_vals) / len(live_vals) if live_vals else base_mean
        z_shift = abs(live_mean - base_mean) / base_std
        drifted = z_shift > 1.5
        if drifted:
            alerts += 1
        drift_features.append(
            {
                "feature": col,
                "baseline_mean": round(base_mean, 3),
                "baseline_std": round(base_std, 3),
                "live_mean": round(live_mean, 3),
                "z_shift": round(z_shift, 3),
                "drift_detected": drifted,
            }
        )
    return {
        "live_sample_count": len(readings),
        "drift_alert_count": alerts,
        "overall_status": "drift_detected" if alerts > 0 else "stable",
        "features": drift_features,
    }
