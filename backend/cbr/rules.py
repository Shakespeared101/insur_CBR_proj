"""
cbr/rules.py — KBAI Domain Rule Base for the REVISE step.

This module implements the REVISION stage of the CBR 4R cycle.

Rules are expressed as first-class knowledge objects, NOT buried in code.
Each rule has:
  - id        : unique rule identifier
  - name      : human-readable label
  - condition : callable(query_problem, retrieved_cases) → bool
  - action    : what the rule does
  - risk_delta: how much to adjust the risk score (+ = more risk, - = less risk)
  - explanation: why this rule exists (domain rationale)

Rules fire in priority order. When action == "force_decline", the decision
is overridden immediately and no further rules change the outcome.
"""
from __future__ import annotations
from typing import List
import statistics


# ── Rule Definition Structure ─────────────────────────────────────────────────

class Rule:
    def __init__(
        self,
        rule_id:     str,
        name:        str,
        condition,              # callable(problem, retrieved) → bool
        action:      str,       # "force_decline" | "increase_risk" | "decrease_risk"
        risk_delta:  float,     # magnitude of adjustment
        explanation: str,
        priority:    int = 5,   # lower number = fires first
    ):
        self.rule_id     = rule_id
        self.name        = name
        self.condition   = condition
        self.action      = action
        self.risk_delta  = risk_delta
        self.explanation = explanation
        self.priority    = priority

    def evaluate(self, problem: dict, retrieved: list) -> bool:
        try:
            return bool(self.condition(problem, retrieved))
        except Exception:
            return False


# ── Helper lambdas ────────────────────────────────────────────────────────────

def _avg_claim(retrieved: list) -> float:
    amounts = [
        c["case"].problem.total_claim_amount
        for c in retrieved if c.get("case")
    ]
    return statistics.mean(amounts) if amounts else 50_000.0


def _pct_declined(retrieved: list) -> float:
    decisions = [
        c["case"].solution.decision
        for c in retrieved if c.get("case")
    ]
    if not decisions:
        return 0.5
    return sum(1 for d in decisions if d == "DECLINE") / len(decisions)


# ── Rule Base ─────────────────────────────────────────────────────────────────
# Ordered by priority (ascending).

RULE_BASE: List[Rule] = [

    Rule(
        rule_id="RULE_001",
        name="Fraud Override",
        condition=lambda p, _: p.get("fraud_reported") == "Y",
        action="force_decline",
        risk_delta=1.0,
        explanation=(
            "Fraud has been explicitly reported on this claim. "
            "Per underwriting policy, all fraud-flagged applications "
            "are mandatorily declined."
        ),
        priority=1,
    ),

    Rule(
        rule_id="RULE_002",
        name="Major Damage No Witnesses",
        condition=lambda p, _: (
            p.get("incident_severity") == "Major Damage"
            and float(p.get("witnesses", 0)) == 0
        ),
        action="increase_risk",
        risk_delta=0.18,
        explanation=(
            "Major damage with zero witnesses is a red flag. "
            "Uncorroborated severe incidents have higher fraud potential."
        ),
        priority=2,
    ),

    Rule(
        rule_id="RULE_003",
        name="Vehicle Theft No Police Report",
        condition=lambda p, _: (
            p.get("incident_type") == "Vehicle Theft"
            and str(p.get("police_report_available", "")).upper() == "NO"
        ),
        action="increase_risk",
        risk_delta=0.15,
        explanation=(
            "Vehicle theft claims without a police report are suspicious. "
            "Legitimate theft victims almost always file a police report."
        ),
        priority=2,
    ),

    Rule(
        rule_id="RULE_004",
        name="Claim Substantially Above Similar Cases",
        condition=lambda p, r: (
            float(p.get("total_claim_amount", 0)) > _avg_claim(r) * 1.5
            and len(r) >= 2
        ),
        action="increase_risk",
        risk_delta=0.12,
        explanation=(
            "This claim is 50% higher than the average of the most similar "
            "historical cases, suggesting potential over-claiming."
        ),
        priority=3,
    ),

    Rule(
        rule_id="RULE_005",
        name="Total Loss High Amount",
        condition=lambda p, _: (
            p.get("incident_severity") == "Total Loss"
            and float(p.get("total_claim_amount", 0)) > 80_000
        ),
        action="increase_risk",
        risk_delta=0.10,
        explanation=(
            "Total loss combined with a very high claim amount "
            "exceeds standard risk tolerance thresholds."
        ),
        priority=3,
    ),

    Rule(
        rule_id="RULE_006",
        name="Multi-Vehicle High Bodily Injury",
        condition=lambda p, _: (
            float(p.get("number_of_vehicles_involved", 1)) >= 3
            and float(p.get("bodily_injuries", 0)) >= 2
        ),
        action="increase_risk",
        risk_delta=0.08,
        explanation=(
            "Multi-vehicle accidents with multiple bodily injuries "
            "have significantly higher liability exposure."
        ),
        priority=4,
    ),

    Rule(
        rule_id="RULE_007",
        name="Loyal Customer Low Claim",
        condition=lambda p, _: (
            float(p.get("months_as_customer", 0)) >= 300
            and float(p.get("total_claim_amount", 0)) < 25_000
        ),
        action="decrease_risk",
        risk_delta=0.12,
        explanation=(
            "Long-tenure customer (25+ years) filing a modest claim. "
            "Loyalty history reduces fraud likelihood."
        ),
        priority=4,
    ),

    Rule(
        rule_id="RULE_008",
        name="Strong Majority of Similar Cases Declined",
        condition=lambda p, r: _pct_declined(r) >= 0.80 and len(r) >= 3,
        action="increase_risk",
        risk_delta=0.08,
        explanation=(
            "80% or more of retrieved similar cases were declined, "
            "indicating a high-risk profile pattern."
        ),
        priority=5,
    ),

    Rule(
        rule_id="RULE_009",
        name="Strong Majority of Similar Cases Approved",
        condition=lambda p, r: _pct_declined(r) <= 0.20 and len(r) >= 3,
        action="decrease_risk",
        risk_delta=0.08,
        explanation=(
            "80% or more of retrieved similar cases were approved, "
            "indicating a low-risk profile pattern."
        ),
        priority=5,
    ),

    Rule(
        rule_id="RULE_010",
        name="Parked Car Minor Damage Low Amount",
        condition=lambda p, _: (
            p.get("incident_type") == "Parked Car"
            and p.get("incident_severity") in ("Trivial Damage", "Minor Damage")
            and float(p.get("total_claim_amount", 999999)) < 15_000
        ),
        action="decrease_risk",
        risk_delta=0.10,
        explanation=(
            "Parked car with minor/trivial damage and low claim amount "
            "is a routine, low-risk claim type."
        ),
        priority=5,
    ),
]


# ── Revision Engine ───────────────────────────────────────────────────────────

def apply_rules(
    problem:          dict,
    retrieved_cases:  list,
    initial_risk:     float,
    initial_decision: str,
) -> dict:
    """
    Fire all applicable rules in priority order and revise the risk score.

    Parameters
    ----------
    problem          : query problem dict
    retrieved_cases  : list of {case, similarity} dicts from RETRIEVE step
    initial_risk     : CBR-derived risk score (0 = low, 1 = high)
    initial_decision : "APPROVE" / "DECLINE" from REUSE step

    Returns
    -------
    {
        "revised_risk":      float,
        "revised_decision":  str,
        "rules_fired":       list of rule trace dicts,
        "forced":            bool   (True if a force_decline fired)
    }
    """
    sorted_rules = sorted(RULE_BASE, key=lambda r: r.priority)

    risk          = initial_risk
    decision      = initial_decision
    forced        = False
    rules_fired   = []

    for rule in sorted_rules:
        if rule.evaluate(problem, retrieved_cases):
            trace = {
                "rule_id":     rule.rule_id,
                "name":        rule.name,
                "action":      rule.action,
                "risk_delta":  rule.risk_delta,
                "explanation": rule.explanation,
            }

            if rule.action == "force_decline":
                decision = "DECLINE"
                risk     = 1.0
                forced   = True
                trace["effect"] = "Decision FORCED to DECLINE (override)"
                rules_fired.append(trace)
                break   # stop — outcome is determined

            elif rule.action == "increase_risk":
                old_risk = risk
                risk     = min(1.0, risk + rule.risk_delta)
                trace["effect"] = (
                    f"Risk increased from {old_risk:.3f} → {risk:.3f}"
                )

            elif rule.action == "decrease_risk":
                old_risk = risk
                risk     = max(0.0, risk - rule.risk_delta)
                trace["effect"] = (
                    f"Risk decreased from {old_risk:.3f} → {risk:.3f}"
                )

            rules_fired.append(trace)

    # Derive decision from revised risk if not forced
    if not forced:
        decision = "DECLINE" if risk >= 0.5 else "APPROVE"

    return {
        "revised_risk":     round(risk, 4),
        "revised_decision": decision,
        "rules_fired":      rules_fired,
        "forced":           forced,
    }
