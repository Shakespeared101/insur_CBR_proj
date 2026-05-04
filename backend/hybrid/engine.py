"""
hybrid/engine.py — Hybrid Decision Engine combining ML and CBR.

Two integration strategies (both applied and logged):

  A) Confidence-Gated:
     - If ML ensemble confidence >= threshold → trust ML alone.
     - If ML ensemble confidence < threshold → invoke CBR to supplement.

  B) Weighted Fusion:
     - hybrid_score = HYBRID_ALPHA * ml_prob + (1 - HYBRID_ALPHA) * cbr_risk
     - Always computed regardless of gating, logged for transparency.

The final decision uses the weighted fusion score by default,
but the gating outcome is separately recorded so the UI can display
which method drove the result.
"""
from __future__ import annotations

from config import ML_CONFIDENCE_THRESHOLD, HYBRID_ALPHA


def run_hybrid(
    ml_result:  dict,
    cbr_result: dict | None,
) -> dict:
    """
    Combine ML and CBR results into a final hybrid decision.

    Parameters
    ----------
    ml_result   : output of predict_ml()  — must include 'ensemble' key
    cbr_result  : output of run_cbr()     — may be None if CBR was skipped

    Returns
    -------
    {
        "final_decision":    str,    # "APPROVE" | "DECLINE"
        "final_risk":        float,  # 0 = low risk, 1 = high risk
        "final_confidence":  float,
        "method_used":       str,    # "ML_ONLY" | "CBR_GATED" | "HYBRID_FUSION"
        "gating_triggered":  bool,   # True if ML confidence < threshold
        "ml_weight":         float,
        "cbr_weight":        float,
        "reasoning":         str,
        "fusion_detail":     dict,
    }
    """
    ml_ensemble  = ml_result["ensemble"]
    ml_prob      = ml_ensemble["probability"]      # P(DECLINE)
    ml_conf      = ml_ensemble["confidence"]
    ml_decision  = ml_ensemble["decision"]

    gating_triggered = ml_conf < ML_CONFIDENCE_THRESHOLD

    # ── Hard-rule override: forced CBR decisions bypass ML confidence entirely ─
    # If RULE_001 (fraud) or any force_decline rule fired, the outcome is
    # non-negotiable regardless of how confident the ML model is.
    cbr_forced = (
        cbr_result is not None
        and cbr_result.get("revise_stage", {}).get("forced", False)
    )
    if cbr_forced:
        cbr_risk_used = cbr_result.get("cbr_risk", 1.0)
        return {
            "final_decision":   "DECLINE",
            "final_risk":       1.0,
            "final_confidence": 1.0,
            "method_used":      "CBR_FORCED",
            "gating_triggered": gating_triggered,
            "ml_weight":        0.0,
            "cbr_weight":       1.0,
            "reasoning": (
                "A mandatory domain rule (e.g. fraud override) forced DECLINE. "
                f"ML probability was {ml_prob:.2f} but rule-based override "
                "takes absolute precedence."
            ),
            "fusion_detail": {
                "ml_probability":  round(ml_prob, 4),
                "ml_confidence":   round(ml_conf, 4),
                "cbr_risk":        round(cbr_risk_used, 4),
                "hybrid_alpha":    HYBRID_ALPHA,
                "threshold_used":  ML_CONFIDENCE_THRESHOLD,
            },
        }

    # ── Strategy A: Confidence-Gated ─────────────────────────────────────────
    if cbr_result is None:
        # CBR was not run (caller chose not to) — fall back to ML only
        method_used  = "ML_ONLY"
        final_risk   = ml_prob
        final_conf   = ml_conf
        final_dec    = ml_decision
        ml_w         = 1.0
        cbr_w        = 0.0
        reasoning    = (
            f"ML confidence = {ml_conf:.0%} — CBR not requested. "
            f"Decision: {final_dec} (risk={final_risk:.0%})."
        )
        cbr_risk_used = None

    elif not gating_triggered:
        # ML is confident enough — use ML decision, still compute fusion
        method_used  = "ML_ONLY"
        ml_w         = 1.0
        cbr_w        = 0.0
        final_risk   = ml_prob
        final_conf   = ml_conf
        final_dec    = ml_decision
        cbr_risk_used = cbr_result.get("cbr_risk", 0.5)
        reasoning    = (
            f"ML confidence = {ml_conf:.0%} ≥ threshold "
            f"({ML_CONFIDENCE_THRESHOLD:.0%}). "
            f"Trusting ML alone: {final_dec} (risk={final_risk:.0%})."
        )

    else:
        # ── Strategy B: Weighted Fusion (CBR supplements low-confidence ML) ──
        method_used   = "HYBRID_FUSION"
        cbr_risk_used = cbr_result.get("cbr_risk", 0.5)
        ml_w          = HYBRID_ALPHA
        cbr_w         = 1.0 - HYBRID_ALPHA

        hybrid_score  = ml_w * ml_prob + cbr_w * cbr_risk_used
        hybrid_score  = round(min(max(hybrid_score, 0.0), 1.0), 4)

        final_risk    = hybrid_score
        final_dec     = "DECLINE" if hybrid_score >= 0.5 else "APPROVE"
        final_conf    = round(max(hybrid_score, 1 - hybrid_score), 4)

        reasoning = (
            f"ML confidence = {ml_conf:.0%} < threshold "
            f"({ML_CONFIDENCE_THRESHOLD:.0%}) → CBR invoked. "
            f"Fusion: {ml_w:.0%}×ML({ml_prob:.2f}) + "
            f"{cbr_w:.0%}×CBR({cbr_risk_used:.2f}) = {hybrid_score:.2f}. "
            f"Decision: {final_dec}."
        )

    return {
        "final_decision":   final_dec,
        "final_risk":       round(final_risk, 4),
        "final_confidence": round(final_conf, 4),
        "method_used":      method_used,
        "gating_triggered": gating_triggered,
        "ml_weight":        ml_w,
        "cbr_weight":       cbr_w,
        "reasoning":        reasoning,
        "fusion_detail": {
            "ml_probability":  round(ml_prob, 4),
            "ml_confidence":   round(ml_conf, 4),
            "cbr_risk":        round(cbr_risk_used, 4) if cbr_risk_used is not None else None,
            "hybrid_alpha":    HYBRID_ALPHA,
            "threshold_used":  ML_CONFIDENCE_THRESHOLD,
        },
    }
