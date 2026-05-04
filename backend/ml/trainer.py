"""
ml/trainer.py — Train Logistic Regression and Random Forest baselines.

Both models are wrapped in sklearn Pipelines (impute → encode → scale → clf)
so they are self-contained and can be pickled/unpickled cleanly.
"""
import joblib
import numpy as np
import pandas as pd
from pathlib import Path
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import LabelEncoder, OneHotEncoder, StandardScaler

from config import MODELS_DIR, RANDOM_STATE, TEST_SIZE
from ml.preprocessor import ML_CATEGORICAL, ML_NUMERIC


def build_pipeline(classifier) -> Pipeline:
    """
    Construct a full sklearn Pipeline:
      1. Numeric branch  : median imputation → StandardScaler
      2. Categorical branch: most-frequent imputation → OneHotEncoder
      3. Classifier
    """
    numeric_tf = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler",  StandardScaler()),
    ])
    categorical_tf = Pipeline([
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("encoder", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
    ])
    preprocessor = ColumnTransformer([
        ("num", numeric_tf,      ML_NUMERIC),
        ("cat", categorical_tf,  ML_CATEGORICAL),
    ])
    return Pipeline([
        ("preprocessor", preprocessor),
        ("clf",          classifier),
    ])


def train_models(df: pd.DataFrame) -> dict:
    """
    Train LR and RF, evaluate on held-out test set, and save models.

    Returns
    -------
    dict with keys: 'lr_report', 'rf_report', 'lr_auc', 'rf_auc'
    """
    X = df[ML_NUMERIC + ML_CATEGORICAL]
    y = df["underwriting_label"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=TEST_SIZE, random_state=RANDOM_STATE, stratify=y
    )

    results = {}

    # ── Logistic Regression ───────────────────────────────────────────────────
    lr_pipe = build_pipeline(
        LogisticRegression(
            max_iter=1000,
            class_weight="balanced",
            random_state=RANDOM_STATE,
        )
    )
    lr_pipe.fit(X_train, y_train)
    lr_pred  = lr_pipe.predict(X_test)
    lr_proba = lr_pipe.predict_proba(X_test)[:, 1]
    results["lr_report"] = classification_report(y_test, lr_pred, output_dict=True)
    results["lr_auc"]    = float(roc_auc_score(y_test, lr_proba))

    # ── Random Forest ─────────────────────────────────────────────────────────
    rf_pipe = build_pipeline(
        RandomForestClassifier(
            n_estimators=200,
            max_depth=10,
            class_weight="balanced",
            random_state=RANDOM_STATE,
        )
    )
    rf_pipe.fit(X_train, y_train)
    rf_pred  = rf_pipe.predict(X_test)
    rf_proba = rf_pipe.predict_proba(X_test)[:, 1]
    results["rf_report"] = classification_report(y_test, rf_pred, output_dict=True)
    results["rf_auc"]    = float(roc_auc_score(y_test, rf_proba))

    # ── Persist ───────────────────────────────────────────────────────────────
    joblib.dump(lr_pipe, MODELS_DIR / "logistic_regression.pkl")
    joblib.dump(rf_pipe, MODELS_DIR / "random_forest.pkl")

    print(f"\n[LR]  AUC = {results['lr_auc']:.4f}")
    print(classification_report(y_test, lr_pred, target_names=["APPROVE", "DECLINE"]))
    print(f"\n[RF]  AUC = {results['rf_auc']:.4f}")
    print(classification_report(y_test, rf_pred, target_names=["APPROVE", "DECLINE"]))

    return results
