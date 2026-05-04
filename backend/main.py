"""
main.py — FastAPI application for the Insurance CBR System.

Endpoints
---------
  POST /predict           — Run the full hybrid CBR+ML pipeline on a new claim
  GET  /cases             — List all cases in the case base (paginated)
  GET  /predictions/{id}  — Retrieve a past prediction with its full trace
  GET  /health            — Health check (case base size, model status)
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from database import (
    get_db, init_db,
    CaseRecord, PredictionRecord,
)
from cbr.case_representation import Case, Problem, Solution, Outcome
from cbr.cbr_engine import set_case_base, run_cbr, retain, get_case_count
from ml.predictor import load_models, predict_ml
from hybrid.engine import run_hybrid


# ── Application setup ─────────────────────────────────────────────────────────

app = FastAPI(
    title="Insurance Underwriting CBR System",
    description=(
        "A Knowledge-Based AI system using the CBR 4R cycle "
        "(Retrieve → Reuse → Revise → Retain) for insurance claim decisions."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],      # tighten in production
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup_event():
    """Load ML models and case base into memory at startup."""
    # 1. Ensure DB tables exist
    init_db()

    # 2. Load ML models
    try:
        load_models()
    except FileNotFoundError:
        print(
            "[WARNING] ML models not found. Run init_system.py first."
        )

    # 3. Load case base from DB
    from database import SessionLocal
    db = SessionLocal()
    try:
        _load_case_base_from_db(db)
    finally:
        db.close()


def _load_case_base_from_db(db: Session):
    """Deserialize all CaseRecord rows into in-memory Case objects."""
    rows   = db.query(CaseRecord).all()
    cases  = []
    for row in rows:
        try:
            cases.append(Case(
                id       = row.id,
                problem  = Problem.from_dict(json.loads(row.problem_json)),
                solution = Solution.from_dict(json.loads(row.solution_json)),
                outcome  = Outcome.from_dict(json.loads(row.outcome_json)),
                source   = row.source or "historical",
            ))
        except Exception as e:
            print(f"[WARN] Skipping malformed case {row.id}: {e}")

    # Load numeric ranges for similarity normalisation
    numeric_ranges = {}
    from database import MetaRecord
    meta_rows = db.query(MetaRecord).all()
    for r in meta_rows:
        numeric_ranges[r.feature] = (r.min_val, r.max_val)

    set_case_base(cases, numeric_ranges)
    print(f"[STARTUP] Case base loaded: {len(cases)} cases.")


# ── Request / Response Models ─────────────────────────────────────────────────

class ClaimInput(BaseModel):
    """Incoming underwriting claim request."""
    # Similarity features (required for CBR)
    fraud_reported:               str   = Field(..., example="N")
    incident_severity:            str   = Field(..., example="Minor Damage")
    incident_type:                str   = Field(..., example="Single Vehicle Collision")
    total_claim_amount:           float = Field(..., example=35000.0)
    policy_deductable:            float = Field(..., example=1000.0)
    months_as_customer:           float = Field(..., example=120.0)
    age:                          float = Field(..., example=42.0)
    witnesses:                    float = Field(..., example=1.0)
    bodily_injuries:              float = Field(..., example=0.0)
    number_of_vehicles_involved:  float = Field(..., example=1.0)
    property_damage:              str   = Field(..., example="NO")

    # Context features (optional — improve ML accuracy)
    insured_sex:                str = "MALE"
    insured_education_level:    str = "College"
    insured_occupation:         str = "other-service"
    authorities_contacted:      str = "Police"
    police_report_available:    str = "NO"
    auto_make:                  str = "Unknown"
    auto_year:                  int = 2000
    injury_claim:               float = 0.0
    vehicle_claim:              float = 0.0
    policy_annual_premium:      float = 1000.0
    insured_relationship:       str = "other-relative"

    # ML-only context
    policy_state:               str = "OH"
    policy_csl:                 str = "250/500"
    umbrella_limit:             float = 0.0
    property_claim:             float = 0.0
    incident_hour_of_the_day:   float = 12.0
    collision_type:             str = "Side Collision"

    model_config = {"extra": "ignore"}


class DecisionResponse(BaseModel):
    prediction_id: str
    final_decision: str
    final_risk:     float
    final_confidence: float
    method_used:    str
    reasoning:      str
    ml_stage:       dict
    cbr_stage:      Optional[dict]
    hybrid_stage:   dict
    timestamp:      str


# ── Endpoints ─────────────────────────────────────────────────────────────────

@app.post("/predict", response_model=DecisionResponse, tags=["Decisions"])
def predict(claim: ClaimInput, db: Session = Depends(get_db)):
    """
    Execute the full hybrid pipeline on a new insurance claim.

    Steps
    -----
    1. ML Stage  — LR + RF ensemble prediction
    2. CBR Stage — 4R cycle (Retrieve → Reuse → Revise)
    3. Hybrid    — Confidence-gated fusion of ML and CBR
    4. Retain    — Store the new case in the case base
    5. Audit     — Persist full trace to DB
    """
    problem = claim.model_dump()
    prediction_id = f"pred_{uuid.uuid4().hex[:10]}"

    # ── 1. ML Stage ───────────────────────────────────────────────────────────
    try:
        ml_result = predict_ml(problem)
    except RuntimeError:
        raise HTTPException(
            status_code=503,
            detail="ML models not loaded. Run init_system.py first.",
        )

    # ── 2. CBR Stage ──────────────────────────────────────────────────────────
    cbr_result = None
    if get_case_count() > 0:
        cbr_result = run_cbr(problem, db_session=None)
    else:
        cbr_result = None

    # ── 3. Hybrid Fusion ──────────────────────────────────────────────────────
    hybrid_result = run_hybrid(ml_result, cbr_result)

    # ── 4. RETAIN — store the new case ───────────────────────────────────────
    retained_case = retain(
        query_problem    = problem,
        final_decision   = hybrid_result["final_decision"],
        final_confidence = hybrid_result["final_confidence"],
        reasoning        = hybrid_result["reasoning"],
        db_session       = db,
    )

    # ── 5. Build the full decision trace ─────────────────────────────────────
    trace = {
        "prediction_id":   prediction_id,
        "input_summary":   {
            k: problem[k]
            for k in [
                "fraud_reported", "incident_severity", "incident_type",
                "total_claim_amount", "witnesses", "bodily_injuries",
            ]
        },
        "ml_stage": {
            "lr":           ml_result["lr"],
            "rf":           ml_result["rf"],
            "ensemble":     ml_result["ensemble"],
            "is_confident": ml_result["is_confident"],
        },
        "cbr_stage": _serialize_cbr(cbr_result),
        "hybrid_stage":    hybrid_result,
        "retained_case_id": retained_case.id,
        "timestamp":       datetime.utcnow().isoformat(),
    }

    # Persist audit record
    record = PredictionRecord(
        id             = prediction_id,
        input_json     = json.dumps(problem),
        trace_json     = json.dumps(trace),
        final_decision = hybrid_result["final_decision"],
        confidence     = hybrid_result["final_confidence"],
    )
    db.add(record)
    db.commit()

    return DecisionResponse(
        prediction_id    = prediction_id,
        final_decision   = hybrid_result["final_decision"],
        final_risk       = hybrid_result["final_risk"],
        final_confidence = hybrid_result["final_confidence"],
        method_used      = hybrid_result["method_used"],
        reasoning        = hybrid_result["reasoning"],
        ml_stage         = trace["ml_stage"],
        cbr_stage        = trace["cbr_stage"],
        hybrid_stage     = hybrid_result,
        timestamp        = trace["timestamp"],
    )


def _serialize_cbr(cbr_result: dict | None) -> dict | None:
    """Strip non-serializable objects from the CBR result for JSON storage."""
    if cbr_result is None:
        return None
    # Remove '_retrieved_objects' which holds Case objects (not JSON-safe)
    safe = {k: v for k, v in cbr_result.items() if k != "_retrieved_objects"}
    return safe


@app.get("/cases", tags=["Case Base"])
def list_cases(
    limit:  int = Query(20, ge=1, le=200, description="Max cases to return"),
    offset: int = Query(0,  ge=0,          description="Pagination offset"),
    source: Optional[str] = Query(None,    description="Filter by source: 'historical' | 'retained'"),
    db: Session = Depends(get_db),
):
    """
    List cases in the case base.

    Returns a paginated list of cases with their problem + solution summaries.
    """
    q = db.query(CaseRecord)
    if source:
        q = q.filter(CaseRecord.source == source)

    total  = q.count()
    rows   = q.order_by(CaseRecord.created_at.desc()).offset(offset).limit(limit).all()

    cases_out = []
    for row in rows:
        try:
            prob = json.loads(row.problem_json)
            sol  = json.loads(row.solution_json)
            cases_out.append({
                "id":         row.id,
                "source":     row.source,
                "created_at": row.created_at.isoformat() if row.created_at else None,
                "decision":   sol.get("decision"),
                "confidence": sol.get("confidence"),
                "summary": {
                    "fraud_reported":    prob.get("fraud_reported"),
                    "incident_severity": prob.get("incident_severity"),
                    "incident_type":     prob.get("incident_type"),
                    "total_claim_amount":prob.get("total_claim_amount"),
                    "witnesses":         prob.get("witnesses"),
                },
            })
        except Exception:
            continue

    return {
        "total":  total,
        "offset": offset,
        "limit":  limit,
        "cases":  cases_out,
    }


@app.get("/predictions/{prediction_id}", tags=["Decisions"])
def get_prediction(prediction_id: str, db: Session = Depends(get_db)):
    """
    Retrieve a past prediction with its full decision trace.
    """
    record = db.query(PredictionRecord).filter(
        PredictionRecord.id == prediction_id
    ).first()

    if not record:
        raise HTTPException(status_code=404, detail="Prediction not found.")

    return {
        "id":             record.id,
        "final_decision": record.final_decision,
        "confidence":     record.confidence,
        "created_at":     record.created_at.isoformat() if record.created_at else None,
        "input":          json.loads(record.input_json),
        "trace":          json.loads(record.trace_json),
    }


@app.get("/health", tags=["System"])
def health():
    """Return system health: case count, model availability."""
    return {
        "status":     "ok",
        "case_count": get_case_count(),
        "timestamp":  datetime.utcnow().isoformat(),
    }
