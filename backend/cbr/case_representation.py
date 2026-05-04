"""
cbr/case_representation.py — Structured Case definition.

This is the core KBAI knowledge structure. Each Case has three distinct parts:
  • problem  — what was observed (human-readable features)
  • solution — what decision was made and why
  • outcome  — what actually happened (ground truth)

Keeping these separate enforces the KBAI principle of separating
knowledge from computation.
"""
from __future__ import annotations
from dataclasses import dataclass, field, asdict
from typing import Optional
import json


@dataclass
class Problem:
    """
    The input description of an underwriting case.
    All fields remain human-readable — NO numeric encoding here.
    """
    # ── Similarity-weighted features (see config.FEATURE_WEIGHTS) ─────────────
    fraud_reported:               str    # "Y" / "N"
    incident_severity:            str    # "Minor Damage" / "Major Damage" / etc.
    incident_type:                str    # "Single Vehicle Collision" / etc.
    total_claim_amount:           float
    policy_deductable:            float
    months_as_customer:           float
    age:                          float
    witnesses:                    float
    bodily_injuries:              float
    number_of_vehicles_involved:  float
    property_damage:              str    # "YES" / "NO"

    # ── Context features (stored for explanation, not similarity) ─────────────
    insured_sex:               str = "MALE"
    insured_education_level:   str = "College"
    insured_occupation:        str = "other-service"
    authorities_contacted:     str = "Police"
    police_report_available:   str = "NO"
    auto_make:                 str = "Unknown"
    auto_year:                 int = 2000
    injury_claim:              float = 0.0
    vehicle_claim:             float = 0.0
    policy_annual_premium:     float = 1000.0
    insured_relationship:      str = "other-relative"

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Problem":
        valid_keys = {f.name for f in cls.__dataclass_fields__.values()
                      if f.name in cls.__dataclass_fields__}
        # Only pass fields that exist in the dataclass
        filtered = {k: v for k, v in d.items()
                    if k in cls.__dataclass_fields__}
        return cls(**filtered)


@dataclass
class Solution:
    """
    The underwriting decision and its rationale.
    """
    decision:   str    # "APPROVE" / "DECLINE"
    confidence: float  # 0.0 – 1.0
    reasoning:  str    # human-readable explanation of the decision

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Solution":
        return cls(**{k: v for k, v in d.items()
                      if k in cls.__dataclass_fields__})


@dataclass
class Outcome:
    """
    Ground-truth information about what happened in this case.
    Used when evaluating whether a retained case was accurate.
    """
    label:             str    # "APPROVE" / "DECLINE" (ground truth)
    claim_amount:      float
    fraud_reported:    str
    incident_severity: str

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Outcome":
        return cls(**{k: v for k, v in d.items()
                      if k in cls.__dataclass_fields__})


@dataclass
class Case:
    """
    Full CBR case = Problem + Solution + Outcome.

    This is the unit of knowledge in the case base.
    """
    id:      str
    problem: Problem
    solution: Solution
    outcome:  Outcome
    source:   str = "historical"   # "historical" | "retained"

    # ── Serialisation ─────────────────────────────────────────────────────────

    def to_dict(self) -> dict:
        return {
            "id":       self.id,
            "problem":  self.problem.to_dict(),
            "solution": self.solution.to_dict(),
            "outcome":  self.outcome.to_dict(),
            "source":   self.source,
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2)

    @classmethod
    def from_dict(cls, d: dict) -> "Case":
        return cls(
            id=d["id"],
            problem=Problem.from_dict(d["problem"]),
            solution=Solution.from_dict(d["solution"]),
            outcome=Outcome.from_dict(d["outcome"]),
            source=d.get("source", "historical"),
        )

    @classmethod
    def from_json(cls, s: str) -> "Case":
        return cls.from_dict(json.loads(s))
