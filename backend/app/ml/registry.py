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
