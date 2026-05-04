"""
cbr/cbr_engine.py — Orchestrates the CBR 4R cycle.

The four stages are explicit and fully traceable:

  1. RETRIEVE — Find the K most similar cases from the case base.
  2. REUSE    — Aggregate their decisions via similarity-weighted voting.
  3. REVISE   — Apply domain rules to adjust or override the reuse decision.
  4. RETAIN   — Store the new case (with its final decision) in the case base.

Each stage returns a structured trace so the UI can display step-by-step reasoning.
"""
from __future__ import annotations
import statistics
import uuid
from typing import List, Optional

from cbr.case_representation import Case, Problem, Solution, Outcome
from cbr.similarity import compute_similarity, explain_similarity
from cbr.rules import apply_rules
from config import TOP_K_CASES, FEATURE_WEIGHTS


# ── In-memory case base (loaded from DB at startup, updated on RETAIN) ────────
_case_base: List[Case] = []
_numeric_ranges: dict  = {}   # {feature: (min, max)}


def set_case_base(cases: List[Case], numeric_ranges: dict):
    """Called once at startup after loading from DB."""
    global _case_base, _numeric_ranges
    _case_base       = cases
    _numeric_ranges  = numeric_ranges


def get_case_count() -> int:
    return len(_case_base)


# ── STEP 1: RETRIEVE ──────────────────────────────────────────────────────────

def retrieve(query_problem: dict, k: int = TOP_K_CASES) -> dict:
    """
    Find the k most similar cases in the case base.

    Returns
    -------
    {
        "retrieved": [
            {
                "rank":         int,
                "case":         Case,
                "similarity":   float,
                "breakdown":    dict,
                "why_similar":  list[str]
            }, ...
        ],
        "total_cases_searched": int
    }
    """
    scored = []
    for case in _case_base:
        sim_result = compute_similarity(
            query_problem,
            case.problem.to_dict(),
            _numeric_ranges,
        )
        scored.append({
            "case":       case,
            "similarity": sim_result["total_similarity"],
            "breakdown":  sim_result["feature_breakdown"],
        })

    # Sort by descending similarity
    scored.sort(key=lambda x: -x["similarity"])
    top_k = scored[:k]

    # Add rank and why-similar bullets
    retrieved = []
    for rank, item in enumerate(top_k, 1):
        sim_result = {
            "total_similarity": item["similarity"],
            "feature_breakdown": item["breakdown"],
        }
        why_similar = explain_similarity(sim_result, item["case"].id)
        retrieved.append({
            "rank":        rank,
            "case":        item["case"],
            "similarity":  item["similarity"],
            "breakdown":   item["breakdown"],
            "why_similar": why_similar,
        })

    return {
        "retrieved":             retrieved,
        "total_cases_searched":  len(_case_base),
    }


# ── STEP 2: REUSE ─────────────────────────────────────────────────────────────

def reuse(retrieved: list) -> dict:
    """
    Aggregate retrieved cases using similarity-weighted voting.

    The reuse decision is:
      - Weighted vote: each case casts a vote proportional to its similarity.
      - Risk score = sum(sim_i if DECLINE_i) / sum(sim_i)

    Returns
    -------
    {
        "decision":      "APPROVE" | "DECLINE",
        "risk_score":    float,   # 0 = low risk, 1 = high risk
        "confidence":    float,
        "vote_summary":  str,
        "vote_detail":   list
    }
    """
    if not retrieved:
        return {
            "decision":    "APPROVE",
            "risk_score":  0.5,
            "confidence":  0.5,
            "vote_summary": "No similar cases found — defaulting to APPROVE",
            "vote_detail":  [],
        }

    total_weight     = 0.0
    decline_weight   = 0.0
    vote_detail      = []

    for item in retrieved:
        case = item["case"]
        sim  = item["similarity"]
        dec  = case.solution.decision

        total_weight  += sim
        if dec == "DECLINE":
            decline_weight += sim

        vote_detail.append({
            "case_id":    case.id,
            "decision":   dec,
            "similarity": round(sim, 4),
            "vote_weight": round(sim, 4),
        })

    risk_score  = decline_weight / total_weight if total_weight > 0 else 0.5
    decision    = "DECLINE" if risk_score >= 0.5 else "APPROVE"
    confidence  = max(risk_score, 1 - risk_score)

    n_decline = sum(1 for v in vote_detail if v["decision"] == "DECLINE")
    n_approve = len(vote_detail) - n_decline
    vote_summary = (
        f"{n_decline} similar case(s) DECLINED, {n_approve} APPROVED "
        f"→ weighted risk = {risk_score:.0%} → leaning {decision}"
    )

    return {
        "decision":     decision,
        "risk_score":   round(risk_score, 4),
        "confidence":   round(confidence, 4),
        "vote_summary": vote_summary,
        "vote_detail":  vote_detail,
    }


# ── STEP 3: REVISE ────────────────────────────────────────────────────────────

def revise(query_problem: dict, retrieved: list, reuse_result: dict) -> dict:
    """
    Apply domain rules to the reuse decision.

    Returns
    -------
    {
        "revised_decision": str,
        "revised_risk":     float,
        "revised_confidence": float,
        "rules_fired":      list,
        "forced":           bool,
        "summary":          str
    }
    """
    revision = apply_rules(
        problem          = query_problem,
        retrieved_cases  = retrieved,
        initial_risk     = reuse_result["risk_score"],
        initial_decision = reuse_result["decision"],
    )

    # Re-compute confidence from revised risk
    risk = revision["revised_risk"]
    conf = max(risk, 1 - risk)

    if revision["forced"]:
        summary = (
            f"RULE_001 triggered: fraud flag forces DECLINE. "
            f"Risk = {risk:.0%}."
        )
    elif revision["rules_fired"]:
        deltas = [
            r["risk_delta"] * (1 if r["action"] == "increase_risk" else -1)
            for r in revision["rules_fired"]
            if r["action"] in ("increase_risk", "decrease_risk")
        ]
        net = sum(deltas)
        direction = "increased" if net > 0 else "decreased"
        summary = (
            f"{len(revision['rules_fired'])} rule(s) fired; "
            f"risk {direction} by {abs(net):.0%}. "
            f"Final risk = {risk:.0%} → {revision['revised_decision']}."
        )
    else:
        summary = (
            f"No rules triggered. Retaining reuse decision: "
            f"{reuse_result['decision']} (risk={risk:.0%})."
        )

    return {
        "revised_decision":    revision["revised_decision"],
        "revised_risk":        revision["revised_risk"],
        "revised_confidence":  round(conf, 4),
        "rules_fired":         revision["rules_fired"],
        "forced":              revision["forced"],
        "summary":             summary,
    }


# ── STEP 4: RETAIN ────────────────────────────────────────────────────────────

def retain(
    query_problem:    dict,
    final_decision:   str,
    final_confidence: float,
    reasoning:        str,
    db_session=None,
) -> Case:
    """
    Store the new case in the in-memory case base and optionally persist to DB.

    Deduplication: if a case with identical problem features already exists
    (same fraud_reported + incident_type + severity + within 5% claim amount),
    it is NOT re-added to avoid bloat.

    Returns the retained Case object.
    """
    # Simple deduplication check
    for existing in _case_base[-50:]:  # check last 50 retained cases
        ep = existing.problem
        qp = query_problem
        if (ep.fraud_reported == qp.get("fraud_reported")
                and ep.incident_type == qp.get("incident_type")
                and ep.incident_severity == qp.get("incident_severity")
                and abs(ep.total_claim_amount - float(qp.get("total_claim_amount", 0)))
                    / max(ep.total_claim_amount, 1) < 0.05):
            # Duplicate — skip
            return existing

    case_id = f"retained_{uuid.uuid4().hex[:8]}"
    label   = final_decision

    new_case = Case(
        id       = case_id,
        problem  = Problem.from_dict(query_problem),
        solution = Solution(
            decision   = final_decision,
            confidence = final_confidence,
            reasoning  = reasoning,
        ),
        outcome  = Outcome(
            label             = label,
            claim_amount      = float(query_problem.get("total_claim_amount", 0)),
            fraud_reported    = query_problem.get("fraud_reported", "N"),
            incident_severity = query_problem.get("incident_severity", "Minor Damage"),
        ),
        source   = "retained",
    )

    # Add to in-memory case base
    _case_base.append(new_case)

    # Persist to DB if session provided
    if db_session is not None:
        import json
        from database import CaseRecord
        record = CaseRecord(
            id            = case_id,
            problem_json  = json.dumps(new_case.problem.to_dict()),
            solution_json = json.dumps(new_case.solution.to_dict()),
            outcome_json  = json.dumps(new_case.outcome.to_dict()),
            source        = "retained",
        )
        db_session.add(record)
        db_session.commit()

    print(f"[RETAIN] Case {case_id} stored. Case base size: {len(_case_base)}")
    return new_case


# ── Full 4R Pipeline ──────────────────────────────────────────────────────────

def run_cbr(
    query_problem: dict,
    db_session=None,
    k: int = TOP_K_CASES,
) -> dict:
    """
    Execute the complete CBR 4R cycle and return a structured trace.

    Returns
    -------
    Full CBR trace dict (used by the hybrid engine + UI).
    """
    # ── 1. RETRIEVE ───────────────────────────────────────────────────────────
    retrieve_result = retrieve(query_problem, k=k)
    retrieved       = retrieve_result["retrieved"]

    # Serialisable version of retrieved (without Case objects)
    retrieved_trace = [
        {
            "rank":       r["rank"],
            "case_id":    r["case"].id,
            "decision":   r["case"].solution.decision,
            "confidence": r["case"].solution.confidence,
            "similarity": r["similarity"],
            "why_similar":r["why_similar"],
            "key_features": {
                "fraud_reported":    r["case"].problem.fraud_reported,
                "incident_severity": r["case"].problem.incident_severity,
                "incident_type":     r["case"].problem.incident_type,
                "total_claim_amount":r["case"].problem.total_claim_amount,
                "witnesses":         r["case"].problem.witnesses,
            },
            "feature_breakdown": {
                feat: {
                    k: v for k, v in info.items()
                    if k in ("query_value", "case_value", "raw_similarity",
                             "contribution", "explanation")
                }
                for feat, info in r["breakdown"].items()
            },
        }
        for r in retrieved
    ]

    # ── 2. REUSE ──────────────────────────────────────────────────────────────
    reuse_result = reuse(retrieved)

    # ── 3. REVISE ─────────────────────────────────────────────────────────────
    revise_result = revise(query_problem, retrieved, reuse_result)

    cbr_risk       = revise_result["revised_risk"]
    cbr_decision   = revise_result["revised_decision"]
    cbr_confidence = revise_result["revised_confidence"]

    return {
        "cbr_decision":   cbr_decision,
        "cbr_risk":       cbr_risk,
        "cbr_confidence": cbr_confidence,

        "retrieve_stage": {
            "total_cases_searched": retrieve_result["total_cases_searched"],
            "k":                    k,
            "retrieved_cases":      retrieved_trace,
        },

        "reuse_stage": {
            "decision":    reuse_result["decision"],
            "risk_score":  reuse_result["risk_score"],
            "confidence":  reuse_result["confidence"],
            "vote_summary":reuse_result["vote_summary"],
            "vote_detail": reuse_result["vote_detail"],
        },

        "revise_stage": {
            "revised_decision": revise_result["revised_decision"],
            "revised_risk":     revise_result["revised_risk"],
            "rules_fired":      revise_result["rules_fired"],
            "forced":           revise_result["forced"],
            "summary":          revise_result["summary"],
        },

        # RETAIN is called by the caller after the hybrid decision is made
        "_retrieved_objects": retrieved,  # for rules.py (not serialised)
    }
