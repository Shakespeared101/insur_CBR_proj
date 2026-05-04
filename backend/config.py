"""
config.py — System-wide constants for the Insurance CBR System.
All knowledge structures are declared here, separate from computation code.
"""
from pathlib import Path

# ── Paths ─────────────────────────────────────────────────────────────────────
BASE_DIR   = Path(__file__).parent
DATA_DIR   = BASE_DIR.parent          # insurance_claims.csv lives here
DATA_PATH  = DATA_DIR / "insurance_claims.csv"
MODELS_DIR = BASE_DIR / "models"
DB_PATH    = BASE_DIR / "insurance_cbr.db"

MODELS_DIR.mkdir(exist_ok=True)

# ── CBR: Feature Weights ──────────────────────────────────────────────────────
# Knowledge representation: each weight encodes domain importance.
# Higher weight → feature contributes more to case similarity.
FEATURE_WEIGHTS: dict[str, float] = {
    "fraud_reported":               0.20,  # strongest signal for risk
    "incident_severity":            0.15,  # damage level drives claim cost
    "total_claim_amount":           0.15,  # direct financial exposure
    "incident_type":                0.10,  # collision vs theft vs parked car
    "policy_deductable":            0.08,  # policyholder skin-in-the-game
    "months_as_customer":           0.07,  # tenure → loyalty signal
    "age":                          0.06,  # demographic risk proxy
    "witnesses":                    0.05,  # corroboration of incident
    "bodily_injuries":              0.05,  # injury severity
    "number_of_vehicles_involved":  0.05,  # complexity of incident
    "property_damage":              0.04,  # additional damage indicator
}

assert abs(sum(FEATURE_WEIGHTS.values()) - 1.0) < 1e-6, \
    "Feature weights must sum to exactly 1.0"

# ── CBR: Feature Types ────────────────────────────────────────────────────────
CATEGORICAL_FEATURES = frozenset({
    "fraud_reported",
    "incident_severity",
    "incident_type",
    "property_damage",
})

NUMERIC_FEATURES = frozenset({
    "total_claim_amount",
    "policy_deductable",
    "months_as_customer",
    "age",
    "witnesses",
    "bodily_injuries",
    "number_of_vehicles_involved",
})

# Incident severity ordering (for partial-match graded similarity)
SEVERITY_ORDER = {
    "Trivial Damage": 0,
    "Minor Damage":   1,
    "Major Damage":   2,
    "Total Loss":     3,
}

# ── CBR: Retrieval Settings ───────────────────────────────────────────────────
TOP_K_CASES = 5

# ── ML Settings ───────────────────────────────────────────────────────────────
ML_CONFIDENCE_THRESHOLD = 0.70   # Below this → always invoke CBR
RANDOM_STATE = 42
TEST_SIZE = 0.20

# ── Hybrid Decision Settings ──────────────────────────────────────────────────
HYBRID_ALPHA = 0.40   # Weight assigned to ML score; CBR gets (1 - alpha)

# ── Underwriting Label Thresholds ─────────────────────────────────────────────
CLAIM_THRESHOLD_PERCENTILE = 75   # Top-quartile claims → DECLINE
# Severities that trigger DECLINE regardless of other factors
AUTO_DECLINE_SEVERITIES = {"Major Damage"}
