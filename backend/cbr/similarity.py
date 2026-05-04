"""
cbr/similarity.py — Feature-weighted, fully explainable similarity engine.

DESIGN PRINCIPLE (KBAI):
  Similarity is NOT a black-box distance metric.
  Every feature contributes a documented, interpretable score.
  The caller always receives a per-feature breakdown so any decision
  can be traced back to specific attribute comparisons.

Similarity types:
  • Categorical exact-match  : sim = 1.0 if equal, 0.0 otherwise
  • Severity graded-match    : sim based on ordinal distance
  • Numeric normalised       : sim = 1 - |q - c| / (max - min)
"""
from __future__ import annotations
from typing import Dict, Tuple
from config import (
    FEATURE_WEIGHTS, CATEGORICAL_FEATURES,
    NUMERIC_FEATURES, SEVERITY_ORDER,
)

# ── Type aliases ──────────────────────────────────────────────────────────────
FeatureBreakdown = Dict[str, dict]


def _sim_categorical(q_val: str, c_val: str) -> float:
    """Exact match: 1.0 or 0.0."""
    return 1.0 if str(q_val).strip() == str(c_val).strip() else 0.0


def _sim_severity(q_val: str, c_val: str) -> float:
    """
    Graded similarity for incident severity using the domain ordering:
      Trivial < Minor < Major < Total Loss.
    Distance = |rank_q - rank_c| / max_possible_distance.
    """
    max_dist = max(SEVERITY_ORDER.values())
    r_q = SEVERITY_ORDER.get(q_val, 1)
    r_c = SEVERITY_ORDER.get(c_val, 1)
    dist = abs(r_q - r_c)
    return 1.0 - (dist / max_dist)


def _sim_numeric(
    q_val: float, c_val: float, feat_min: float, feat_max: float
) -> float:
    """
    Normalised difference similarity.
    sim = 1 - |q - c| / (max - min)
    Clipped to [0, 1].
    """
    span = feat_max - feat_min
    if span == 0:
        return 1.0   # constant feature → always identical
    dist = abs(float(q_val) - float(c_val)) / span
    return max(0.0, 1.0 - dist)


# ── Public API ────────────────────────────────────────────────────────────────

def compute_similarity(
    query_problem: dict,
    case_problem:  dict,
    numeric_ranges: Dict[str, Tuple[float, float]],
) -> dict:
    """
    Compute weighted similarity between a query and a stored case.

    Parameters
    ----------
    query_problem  : problem dict from the new applicant
    case_problem   : problem dict from the stored case
    numeric_ranges : {feature: (min, max)} for normalisation

    Returns
    -------
    {
        "total_similarity": float,
        "feature_breakdown": {
            feature_name: {
                "query_value"  : any,
                "case_value"   : any,
                "raw_similarity": float,   # before weighting
                "weight"       : float,
                "contribution" : float,    # weight × raw_similarity
                "explanation"  : str,
            }, ...
        }
    }
    """
    total = 0.0
    breakdown: FeatureBreakdown = {}

    for feature, weight in FEATURE_WEIGHTS.items():
        q_val = query_problem.get(feature)
        c_val = case_problem.get(feature)

        # ── Compute raw similarity ────────────────────────────────────────────
        if feature == "incident_severity":
            raw_sim  = _sim_severity(str(q_val), str(c_val))
            sim_type = "graded-ordinal"
        elif feature in CATEGORICAL_FEATURES:
            raw_sim  = _sim_categorical(str(q_val), str(c_val))
            sim_type = "exact-match"
        else:  # numeric
            rng = numeric_ranges.get(feature, (0, 1))
            raw_sim  = _sim_numeric(
                float(q_val or 0), float(c_val or 0),
                rng[0], rng[1]
            )
            sim_type = "normalised-numeric"

        contribution = weight * raw_sim
        total       += contribution

        # Build human-readable explanation
        if raw_sim == 1.0:
            explanation = f"Exact match on '{feature}'"
        elif raw_sim == 0.0:
            explanation = f"Complete mismatch on '{feature}'"
        elif sim_type == "graded-ordinal":
            explanation = (
                f"Severity differs: query='{q_val}' vs case='{c_val}'"
            )
        else:
            pct = int(raw_sim * 100)
            explanation = (
                f"Values close ({pct}% similar): "
                f"query={q_val:.1f} vs case={c_val:.1f}"
                if isinstance(q_val, (int, float)) else
                f"{pct}% similar"
            )

        breakdown[feature] = {
            "query_value":    q_val,
            "case_value":     c_val,
            "raw_similarity": round(raw_sim, 4),
            "weight":         weight,
            "contribution":   round(contribution, 4),
            "sim_type":       sim_type,
            "explanation":    explanation,
        }

    return {
        "total_similarity": round(total, 4),
        "feature_breakdown": breakdown,
    }


def explain_similarity(sim_result: dict, case_id: str) -> list[str]:
    """
    Produce a list of bullet-point strings explaining WHY two cases are similar.
    Used in the decision trace for the explanation panel.
    """
    bd = sim_result["feature_breakdown"]
    bullets = []
    for feat, info in sorted(bd.items(), key=lambda x: -x[1]["contribution"]):
        if info["raw_similarity"] >= 0.85:
            bullets.append(
                f"✓ {feat}: {info['explanation']} "
                f"(+{info['contribution']:.3f} to similarity)"
            )
        elif info["raw_similarity"] <= 0.20:
            bullets.append(
                f"✗ {feat}: {info['explanation']} "
                f"(only +{info['contribution']:.3f})"
            )
    return bullets[:5]   # top 5 drivers
