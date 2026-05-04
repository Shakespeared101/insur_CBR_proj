"""
ml/predictor.py — Load saved models and make predictions with confidence levels.

Returns structured predictions including which model was most confident.
"""
import joblib
import numpy as np
import pandas as pd
from pathlib import Path
from typing import Any

from config import MODELS_DIR, ML_CONFIDENCE_THRESHOLD
from ml.preprocessor import ML_CATEGORICAL, ML_NUMERIC


# ── Module-level singletons (loaded once at startup) ──────────────────────────
_lr_model = None
_rf_model = None


def load_models():
    """Load both pickled pipelines into memory. Called once at API startup."""
    global _lr_model, _rf_model
    lr_path = MODELS_DIR / "logistic_regression.pkl"
    rf_path = MODELS_DIR / "random_forest.pkl"

    if not lr_path.exists() or not rf_path.exists():
        raise FileNotFoundError(
            "ML models not found. Run init_system.py first."
        )

    _lr_model = joblib.load(lr_path)
    _rf_model = joblib.load(rf_path)
    print("[ML] Models loaded successfully.")


def _build_input_df(problem: dict) -> pd.DataFrame:
    """Convert a CBR problem dict into a single-row DataFrame for sklearn."""
    row = {f: [problem.get(f, None)] for f in ML_NUMERIC + ML_CATEGORICAL}
    return pd.DataFrame(row)


def predict_ml(problem: dict) -> dict:
    """
    Run both ML models on the problem dict and return a unified result.

    Returns
    -------
    {
        "lr":  { "decision", "probability", "confidence_label" },
        "rf":  { "decision", "probability", "confidence_label" },
        "ensemble": { "decision", "probability", "confidence_label" },
        "is_confident": bool
    }
    """
    if _lr_model is None or _rf_model is None:
        raise RuntimeError("Call load_models() before predict_ml().")

    X = _build_input_df(problem)

    lr_proba = float(_lr_model.predict_proba(X)[0, 1])   # P(DECLINE)
    rf_proba = float(_rf_model.predict_proba(X)[0, 1])

    # Simple ensemble: average
    ensemble_proba = (lr_proba + rf_proba) / 2.0

    def _label(p: float) -> dict:
        decision = "DECLINE" if p >= 0.5 else "APPROVE"
        conf = max(p, 1 - p)                              # in [0.5, 1.0]
        if conf >= 0.80:
            conf_label = "HIGH"
        elif conf >= ML_CONFIDENCE_THRESHOLD:
            conf_label = "MEDIUM"
        else:
            conf_label = "LOW"
        return {
            "decision":         decision,
            "probability":      round(p, 4),
            "confidence":       round(conf, 4),
            "confidence_label": conf_label,
        }

    ensemble = _label(ensemble_proba)

    return {
        "lr":           _label(lr_proba),
        "rf":           _label(rf_proba),
        "ensemble":     ensemble,
        "is_confident": ensemble["confidence_label"] in {"HIGH", "MEDIUM"},
    }
