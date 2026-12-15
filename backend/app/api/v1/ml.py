"""AI/ML Manufacturing Intelligence APIs."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, require_permissions
from app.models.auth import User
from app.models.intelligence import MLModelRecord
from app.models.machines import Machine
from app.schemas.customers import (
    AnomalyDetectRequest,
    DefectClassifyRequest,
    DemandForecastRequest,
    EfficiencyPredictRequest,
    InventoryForecastRequest,
    MLModelRecordOut,
    MachineFailurePredictRequest,
)
from app.ml.registry import (
    compute_sensor_drift_report,
    get_model_feature_importance,
    predict_fleet_machine_failures,
    predict_with_model,
    train_all_models,
)
from app.services.analytics_service import identify_bottlenecks
from app.services.audit_service import log_audit

router = APIRouter(prefix="/ml", tags=["AI/ML Manufacturing Intelligence"])


@router.get("/models", response_model=List[MLModelRecordOut])
def list_models(db: Session = Depends(get_db), _current_user: User = Depends(get_current_user)):
    """List all locally trained Scikit-learn models and their validated test-split metrics."""
    models = db.query(MLModelRecord).order_by(MLModelRecord.id.asc()).all()
    if not models:
        models = train_all_models(db)
    return models


@router.post("/train", response_model=List[MLModelRecordOut])
def retrain_models(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("ml:train")),
):
    """Train or retrain all 6 local Scikit-learn models from local datasets."""
    models = train_all_models(db)
    log_audit(
        db,
        action="ml_models_retrained",
        entity_type="ml_model",
        user_id=current_user.id,
        username=current_user.username,
        details={"model_count": len(models)},
    )
    db.commit()
    return models


@router.post("/predict/machine-failure")
def predict_machine_failure(
    payload: MachineFailurePredictRequest,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    result = predict_with_model("machine_failure", payload.model_dump(), db)
    if payload.machine_id:
        machine = db.query(Machine).filter(Machine.id == payload.machine_id).first()
        if not machine:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Machine not found")
        machine.failure_risk_level = result["prediction"]["risk_level"]
        machine.health_score = result["prediction"]["estimated_health_score"]
        db.commit()
        result["machine_updated"] = machine.machine_code
    return result


@router.post("/predict/demand")
def predict_demand(
    payload: DemandForecastRequest,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    return predict_with_model("demand_forecast", payload.model_dump(), db)


@router.post("/predict/inventory")
def predict_inventory_requirement(
    payload: InventoryForecastRequest,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    return predict_with_model("inventory_requirement", payload.model_dump(), db)


@router.post("/predict/defect")
def classify_defect(
    payload: DefectClassifyRequest,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    return predict_with_model("defect_classification", payload.model_dump(), db)


@router.post("/predict/efficiency")
def predict_efficiency(
    payload: EfficiencyPredictRequest,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    return predict_with_model("efficiency_prediction", payload.model_dump(), db)


@router.post("/predict/anomaly")
def detect_sensor_anomaly(
    payload: AnomalyDetectRequest,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    return predict_with_model("anomaly_detection", payload.model_dump(), db)


@router.get("/insights")
def get_operational_insights(db: Session = Depends(get_db), _current_user: User = Depends(get_current_user)):
    """Synthesize local operational bottlenecks and ML-driven recommendations."""
    bottlenecks = identify_bottlenecks(db)
    machines = db.query(Machine).all()
    high_risk = [m for m in machines if m.failure_risk_level in ("high", "critical")]
    recommendations = [b["recommendation"] for b in bottlenecks["bottlenecks"]]
    for m in high_risk:
        recommendations.append(
            f"Preventive inspection recommended for {m.machine_code} ({m.name}): failure risk={m.failure_risk_level}, health={m.health_score:.1f}%."
        )
    if not recommendations:
        recommendations.append("All production lines operating within nominal parameters.")
    return {
        "bottlenecks": bottlenecks,
        "high_risk_machine_count": len(high_risk),
        "recommendations": recommendations,
    }


@router.get("/models/{model_key}/features")
def get_model_features(
    model_key: str,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Return feature importance breakdown and validated test metrics for a trained model."""
    rec = db.query(MLModelRecord).filter(MLModelRecord.model_key == model_key).first()
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Unknown ML model '{model_key}'")
    return get_model_feature_importance(model_key, db)


@router.post("/predict/batch-machine-failure")
def predict_fleet_failure_batch(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Score all registered factory machines using latest sensor telemetry and ML failure classifier."""
    return predict_fleet_machine_failures(db)


@router.get("/drift")
def get_ml_sensor_drift(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Evaluate feature distribution shift between live sensor telemetry and training dataset."""
    return compute_sensor_drift_report(db)
