"""Inference endpoint — run Neuroformer on session features."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
import pandas as pd

from sankalp.api.schemas import PredictionRequest, RiskPrediction, RiskTier
from sankalp.api.dependencies import get_inference_engine
from sankalp.core.risk import classify_risk, DISCLAIMER
from sankalp.ml.inference import InferenceEngine
from sankalp.api.dependencies import get_db
from sqlalchemy.orm import Session


@router.post("/predict", response_model=RiskPrediction)
def predict(
    body: PredictionRequest,
) -> RiskPrediction:
    """Run Neuroformer inference on provided features.

    Pass features as a dict of ``{feature_name: value}`` in the
    request body.  The features must match the model's expected
    feature columns.
    """
    engine = get_inference_engine()
    if engine is None:
        raise HTTPException(
            status_code=503,
            detail=(
                "Model not loaded. Train a model first with "
                "'python scripts/train_baseline.py'"
            ),
        )

    if body.features is None:
        raise HTTPException(
            status_code=422,
            detail="Either 'features' dict or 'session_id' must be provided",
        )

    # Build a single-row DataFrame from the features dict
    df = pd.DataFrame([body.features])

    # Verify all required feature columns are present
    missing = set(engine.feature_columns) - set(df.columns)
    if missing:
        raise HTTPException(
            status_code=422,
            detail=f"Missing feature columns: {sorted(missing)}",
        )

    risk_score = float(engine.predict_risk_score(df)[0])
    risk_tier = classify_risk(risk_score)

    return RiskPrediction(
        session_id=body.session_id or "direct",
        risk_score=round(risk_score, 4),
        risk_tier=RiskTier(risk_tier.value),
        threshold_used=0.5,
        disclaimer=DISCLAIMER,
    )

@router.get("/predict/{session_id}", response_model=RiskPrediction)
def predict_live_session(session_id: str, db: Session = Depends(get_db)):
    """Extract features for a live playing session and return the AI prediction."""
    engine = get_inference_engine()
    if engine is None:
        raise HTTPException(
            status_code=503,
            detail="Model not loaded. Please train a model first."
        )

    from sankalp.core.features import extract_single_session_features
    features_dict = extract_single_session_features(session_id, db)
    
    if not features_dict:
        raise HTTPException(status_code=404, detail="Session not found or has no data.")

    # Fill missing features with 0 (since StandardScaler expects exact columns)
    for col in engine.feature_columns:
        if col not in features_dict:
            features_dict[col] = 0.0

    df = pd.DataFrame([features_dict])
    
    risk_score = float(engine.predict_risk_score(df)[0])
    risk_tier = classify_risk(risk_score)

    return RiskPrediction(
        session_id=session_id,
        risk_score=round(risk_score, 4),
        risk_tier=RiskTier(risk_tier.value),
        threshold_used=0.5,
        disclaimer=DISCLAIMER,
    )
