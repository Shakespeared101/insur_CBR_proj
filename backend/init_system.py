"""
init_system.py — One-time system initialisation script.

Run this ONCE before starting the API server:

    cd backend
    python init_system.py

What it does:
  1. Creates the SQLite database and tables.
  2. Loads insurance_claims.csv, cleans it, labels it.
  3. Trains Logistic Regression and Random Forest models → saves .pkl files.
  4. Populates the case base in the DB (CaseRecord rows).
  5. Stores numeric feature ranges in MetaRecord.
"""
import sys
import json
import uuid
from pathlib import Path

# ── Make sure 'backend/' is on the path ──────────────────────────────────────
sys.path.insert(0, str(Path(__file__).parent))

import pandas as pd
from database import init_db, SessionLocal, CaseRecord, MetaRecord
from ml.preprocessor import load_and_clean, build_label, get_feature_ranges, extract_cbr_problem
from ml.trainer import train_models
from config import DATA_PATH


def main():
    print("=" * 60)
    print("  Insurance CBR System — Initialisation")
    print("=" * 60)

    # ── Step 1: Create DB schema ──────────────────────────────────────────────
    print("\n[1/5] Creating database schema...")
    init_db()
    print("      Database ready.")

    # ── Step 2: Load and clean data ───────────────────────────────────────────
    print(f"\n[2/5] Loading data from {DATA_PATH} ...")
    df_raw = load_and_clean(str(DATA_PATH))
    print(f"      Loaded {len(df_raw)} rows.")

    # ── Step 3: Build labels and compute numeric ranges ───────────────────────
    print("\n[3/5] Building labels and feature ranges...")
    df, claim_threshold = build_label(df_raw)
    # build_label returns 0/1 in 'underwriting_label'; convert to string labels
    df["label"] = df["underwriting_label"].map({1: "DECLINE", 0: "APPROVE"})
    n_decline = (df["label"] == "DECLINE").sum()
    n_approve = (df["label"] == "APPROVE").sum()
    print(f"      Claim threshold (75th pct): ${claim_threshold:,.0f}")
    print(f"      DECLINE: {n_decline}  |  APPROVE: {n_approve}")

    # get_feature_ranges returns {feat: {"min": ..., "max": ...}}
    numeric_ranges_raw = get_feature_ranges(df)
    # Convert to tuple format used by CBR engine: {feat: (min, max)}
    numeric_ranges = {
        feat: (info["min"], info["max"])
        for feat, info in numeric_ranges_raw.items()
    }
    print(f"      Computed ranges for {len(numeric_ranges)} numeric features.")

    # ── Step 4: Train ML models ───────────────────────────────────────────────
    print("\n[4/5] Training ML models...")
    train_models(df)
    print("      Models saved to backend/models/")

    # ── Step 5: Populate case base in DB ─────────────────────────────────────
    print("\n[5/5] Populating case base in database...")

    db = SessionLocal()
    try:
        # Clear existing cases to avoid duplicates on re-run
        existing = db.query(CaseRecord).count()
        if existing > 0:
            print(f"      Clearing {existing} existing case records...")
            db.query(CaseRecord).delete()
            db.query(MetaRecord).delete()
            db.commit()

        # Store numeric ranges in MetaRecord
        for feature, (fmin, fmax) in numeric_ranges.items():
            db.add(MetaRecord(
                feature=feature,
                min_val=fmin,
                max_val=fmax,
            ))

        # Populate case records
        batch_size = 500
        total      = len(df)
        stored     = 0

        for i in range(0, total, batch_size):
            chunk = df.iloc[i: i + batch_size]
            records = []
            for _, row in chunk.iterrows():
                problem_dict = extract_cbr_problem(row)
                decision     = str(row["label"])
                claim_amount = float(row.get("total_claim_amount", 0))
                fraud        = str(row.get("fraud_reported", "N"))
                severity     = str(row.get("incident_severity", "Minor Damage"))

                solution_dict = {
                    "decision":   decision,
                    "confidence": 0.80,
                    "reasoning":  (
                        "Historical case label derived from underwriting rules: "
                        f"fraud={fraud}, severity={severity}, "
                        f"claim=${claim_amount:,.0f}."
                    ),
                }
                outcome_dict = {
                    "label":             decision,
                    "claim_amount":      claim_amount,
                    "fraud_reported":    fraud,
                    "incident_severity": severity,
                }

                case_id = f"hist_{uuid.uuid4().hex[:8]}"
                records.append(CaseRecord(
                    id            = case_id,
                    problem_json  = json.dumps(problem_dict),
                    solution_json = json.dumps(solution_dict),
                    outcome_json  = json.dumps(outcome_dict),
                    source        = "historical",
                ))

            db.bulk_save_objects(records)
            db.commit()
            stored += len(records)
            print(f"      Stored {stored}/{total} cases...", end="\r")

        print(f"\n      Case base populated: {stored} cases.")

    finally:
        db.close()

    print("\n" + "=" * 60)
    print("  Initialisation complete!")
    print("  Start the API server with:")
    print("    cd backend && uvicorn main:app --reload --port 8000")
    print("=" * 60)


if __name__ == "__main__":
    main()
