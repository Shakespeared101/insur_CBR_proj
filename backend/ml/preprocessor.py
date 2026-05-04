"""
ml/preprocessor.py — Data cleaning, feature engineering, and label creation.

Labelling rule (domain knowledge):
  DECLINE if:
    - fraud_reported == 'Y'   (explicit fraud flag)
    - incident_severity in AUTO_DECLINE_SEVERITIES ('Major Damage')
    - total_claim_amount > 75th-percentile threshold

  Otherwise: APPROVE
"""
import numpy as np
import pandas as pd
from pathlib import Path
from typing import Tuple

from config import (
    DATA_DIR, CLAIM_THRESHOLD_PERCENTILE,
    AUTO_DECLINE_SEVERITIES,
)


# ── All model features used for ML (sklearn pipeline) ─────────────────────────
ML_NUMERIC = [
    "months_as_customer", "age", "policy_deductable", "policy_annual_premium",
    "umbrella_limit", "total_claim_amount", "injury_claim", "property_claim",
    "vehicle_claim", "number_of_vehicles_involved", "bodily_injuries",
    "witnesses", "incident_hour_of_the_day",
]

ML_CATEGORICAL = [
    "policy_state", "policy_csl", "insured_sex", "insured_education_level",
    "insured_occupation", "insured_relationship", "incident_type",
    "collision_type", "incident_severity", "authorities_contacted",
    "property_damage", "police_report_available", "auto_make",
]

ALL_ML_FEATURES = ML_NUMERIC + ML_CATEGORICAL


def load_and_clean(csv_path: Path = None) -> pd.DataFrame:
    """
    Load the CSV, replace sentinel '?' with NaN,
    drop the unused last column, and impute missing values.
    """
    if csv_path is None:
        csv_path = DATA_DIR / "insurance_claims.csv"

    df = pd.read_csv(csv_path)

    # Replace '?' sentinel with NaN
    df.replace("?", np.nan, inplace=True)

    # Drop useless trailing column
    if "_c39" in df.columns:
        df.drop(columns=["_c39"], inplace=True)

    # ── Impute numeric columns with median ────────────────────────────────────
    for col in ML_NUMERIC:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
            df[col] = df[col].fillna(df[col].median())

    # ── Impute categorical with mode ──────────────────────────────────────────
    for col in ML_CATEGORICAL + ["fraud_reported", "incident_severity",
                                  "property_damage", "police_report_available",
                                  "incident_type"]:
        if col in df.columns:
            mode_val = df[col].mode(dropna=True)
            if len(mode_val) > 0:
                df[col] = df[col].fillna(mode_val[0])

    # Ensure claim columns are non-negative
    for col in ["total_claim_amount", "injury_claim", "property_claim", "vehicle_claim"]:
        if col in df.columns:
            df[col] = df[col].clip(lower=0)

    return df


def build_label(df: pd.DataFrame) -> Tuple[pd.DataFrame, float]:
    """
    Apply domain-rule labelling.

    Returns
    -------
    df : DataFrame with added 'underwriting_label' column (0=APPROVE, 1=DECLINE)
    threshold : the claim-amount cutoff used
    """
    threshold = df["total_claim_amount"].quantile(CLAIM_THRESHOLD_PERCENTILE / 100)

    conditions = (
        (df["fraud_reported"] == "Y") |
        (df["incident_severity"].isin(AUTO_DECLINE_SEVERITIES)) |
        (df["total_claim_amount"] > threshold)
    )

    df["underwriting_label"] = conditions.astype(int)  # 1 = DECLINE
    return df, float(threshold)


def get_feature_ranges(df: pd.DataFrame) -> dict:
    """Compute min/max for each numeric CBR feature (for similarity normalisation)."""
    from config import NUMERIC_FEATURES
    ranges = {}
    for feat in NUMERIC_FEATURES:
        if feat in df.columns:
            ranges[feat] = {
                "min": float(df[feat].min()),
                "max": float(df[feat].max()),
            }
    return ranges


def extract_cbr_problem(row: pd.Series) -> dict:
    """
    Extract the human-readable CBR problem representation from a DataFrame row.
    This is what gets stored in the case base.
    """
    return {
        "fraud_reported":               str(row.get("fraud_reported", "N")),
        "incident_severity":            str(row.get("incident_severity", "Minor Damage")),
        "incident_type":                str(row.get("incident_type", "Multi-vehicle Collision")),
        "total_claim_amount":           float(row.get("total_claim_amount", 0)),
        "policy_deductable":            float(row.get("policy_deductable", 1000)),
        "months_as_customer":           float(row.get("months_as_customer", 100)),
        "age":                          float(row.get("age", 35)),
        "witnesses":                    float(row.get("witnesses", 1)),
        "bodily_injuries":              float(row.get("bodily_injuries", 0)),
        "number_of_vehicles_involved":  float(row.get("number_of_vehicles_involved", 1)),
        "property_damage":              str(row.get("property_damage", "NO")),
        # Extra context (not used in similarity, but stored for explanation)
        "insured_sex":                  str(row.get("insured_sex", "MALE")),
        "insured_education_level":      str(row.get("insured_education_level", "College")),
        "insured_occupation":           str(row.get("insured_occupation", "other-service")),
        "authorities_contacted":        str(row.get("authorities_contacted", "Police")),
        "police_report_available":      str(row.get("police_report_available", "NO")),
        "auto_make":                    str(row.get("auto_make", "Unknown")),
        "auto_year":                    int(row.get("auto_year", 2000)),
        "injury_claim":                 float(row.get("injury_claim", 0)),
        "vehicle_claim":                float(row.get("vehicle_claim", 0)),
        "policy_annual_premium":        float(row.get("policy_annual_premium", 1000)),
        "insured_relationship":         str(row.get("insured_relationship", "other-relative")),
    }
