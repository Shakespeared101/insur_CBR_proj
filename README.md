# Insurance Underwriting CBR System

A Knowledge-Based AI (KBAI) system for insurance claim underwriting that implements the full **Case-Based Reasoning (CBR) 4R cycle** — Retrieve, Reuse, Revise, Retain — combined with a Machine Learning baseline and a Hybrid Decision Engine.

Every decision is fully explainable: no black-box outcomes.

---

## Features

- **CBR 4R Cycle** — explicit Retrieve → Reuse → Revise → Retain stages, each producing a traceable output
- **Explainable Similarity** — per-feature breakdown showing exactly why two cases are similar
- **Rule-Based Revision** — 10 domain rules that log and justify every risk adjustment
- **ML Baseline** — Logistic Regression + Random Forest ensemble (AUC ≈ 0.95 / 0.96)
- **Hybrid Fusion** — confidence-gated CBR invocation + weighted score fusion
- **Full Audit Log** — every prediction stored with complete reasoning trace
- **React UI** — claim form, ML vs CBR comparison, similar cases panel, step-by-step explanation

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React 18, Vite, React Router |
| Backend | FastAPI, Python 3.13 |
| ML | scikit-learn (Logistic Regression + Random Forest) |
| CBR | Custom 4R engine with feature-weighted similarity |
| Database | SQLite via SQLAlchemy |
| Serialisation | Pydantic, Joblib |

---

## Project Structure

```
insur_CBR_proj/
├── insurance_claims.csv       Raw dataset (1000 rows)
├── ARCHITECTURE.txt           Detailed system design & pipeline diagrams
│
├── backend/
│   ├── config.py              Feature weights, thresholds, paths
│   ├── database.py            SQLAlchemy ORM
│   ├── init_system.py         One-time setup script
│   ├── main.py                FastAPI application
│   ├── requirements.txt
│   ├── cbr/
│   │   ├── case_representation.py
│   │   ├── similarity.py
│   │   ├── rules.py
│   │   └── cbr_engine.py
│   ├── ml/
│   │   ├── preprocessor.py
│   │   ├── trainer.py
│   │   └── predictor.py
│   └── hybrid/
│       └── engine.py
│
└── frontend/
    ├── package.json
    ├── vite.config.js
    └── src/
        ├── App.jsx
        ├── services/api.js
        └── components/
            ├── InputForm.jsx
            ├── DecisionPage.jsx
            ├── MLvsCBRPanel.jsx
            ├── SimilarCasesPanel.jsx
            ├── ExplanationPanel.jsx
            └── CaseBasePage.jsx
```

---

## Setup & Installation

### Prerequisites

- Python 3.13 (must match the `uvicorn` executable — run `which uvicorn` to confirm)
- Node.js 18+

### 1. Install backend dependencies

```bash
cd backend
pip3.13 install -r requirements.txt
```

### 2. Initialise the system (run once)

This trains the ML models, builds the case base, and sets up the database.

```bash
cd backend
python3.13 init_system.py
```

> **Important:** Always use `python3.13` (not `python`) to match the Python that uvicorn uses. Using a different Python version produces incompatible `.pkl` files.

Expected output:
```
[1/5] Creating database schema...
[2/5] Loading data... 1000 rows
[3/5] Building labels... DECLINE: 499 | APPROVE: 501
[4/5] Training ML models... LR AUC=0.95, RF AUC=0.96
[5/5] Populating case base... 1000 cases
Initialisation complete!
```

### 3. Start the backend

```bash
cd backend
uvicorn main:app --reload --port 8000
```

API will be available at [http://localhost:8000](http://localhost:8000).  
Interactive docs: [http://localhost:8000/docs](http://localhost:8000/docs)

### 4. Start the frontend

```bash
cd frontend
npm install
npm run dev
```

App will open at [http://localhost:3000](http://localhost:3000).

---

## API Reference

### `POST /predict`

Run the full hybrid CBR + ML pipeline on a new claim.

**Request body** (key fields):

| Field | Type | Example |
|---|---|---|
| `fraud_reported` | string | `"N"` |
| `incident_severity` | string | `"Minor Damage"` |
| `incident_type` | string | `"Single Vehicle Collision"` |
| `total_claim_amount` | float | `35000.0` |
| `witnesses` | float | `1.0` |
| `bodily_injuries` | float | `0.0` |
| `months_as_customer` | float | `120.0` |
| `age` | float | `42.0` |

**Response:**
```json
{
  "prediction_id": "pred_abc123",
  "final_decision": "APPROVE",
  "final_risk": 0.312,
  "final_confidence": 0.688,
  "method_used": "HYBRID_FUSION",
  "reasoning": "...",
  "ml_stage": { "lr": {...}, "rf": {...}, "ensemble": {...} },
  "cbr_stage": { "retrieve_stage": {...}, "reuse_stage": {...}, "revise_stage": {...} },
  "hybrid_stage": { "fusion_detail": {...} }
}
```

### `GET /cases`

List cases in the case base with pagination.

| Query param | Default | Description |
|---|---|---|
| `limit` | 20 | Max cases to return (1–200) |
| `offset` | 0 | Pagination offset |
| `source` | — | Filter: `historical` or `retained` |

### `GET /predictions/{id}`

Retrieve a past prediction with its full decision trace.

### `GET /health`

Liveness check — returns case count and timestamp.

---

## Decision Logic

### Data Labelling

Claims are labelled DECLINE if any of the following:
- `fraud_reported == 'Y'`
- `incident_severity == 'Major Damage'`
- `total_claim_amount > 75th percentile` (≈ $70,592)

### CBR Similarity

Three similarity functions, all returning per-feature explanations:
- **Exact-match** — categorical features (fraud flag, incident type, property damage)
- **Graded-ordinal** — severity (Trivial < Minor < Major < Total Loss)
- **Normalised numeric** — `sim = 1 - |q - c| / (max - min)`

### Revision Rules (REVISE step)

| Rule | Condition | Effect |
|---|---|---|
| RULE_001 | Fraud reported | Force DECLINE (override all) |
| RULE_002 | Major damage + 0 witnesses | Risk +18% |
| RULE_003 | Vehicle theft + no police report | Risk +15% |
| RULE_004 | Claim > 150% of similar cases avg | Risk +12% |
| RULE_005 | Total loss + claim > $80k | Risk +10% |
| RULE_006 | 3+ vehicles + 2+ bodily injuries | Risk +8% |
| RULE_007 | 300+ months customer + claim < $25k | Risk -12% |
| RULE_008 | ≥80% similar cases declined | Risk +8% |
| RULE_009 | ≥80% similar cases approved | Risk -8% |
| RULE_010 | Parked car + minor/trivial + < $15k | Risk -10% |

### Hybrid Fusion

```
If ML confidence < 0.70:
    hybrid_score = 0.40 × ML_probability + 0.60 × CBR_risk
    method = HYBRID_FUSION

If ML confidence >= 0.70:
    hybrid_score = ML_probability
    method = ML_ONLY

final_decision = DECLINE if hybrid_score >= 0.50 else APPROVE
```

---

## Re-training Models

If you need to re-run initialisation (e.g., after code changes):

```bash
cd backend
python3.13 init_system.py
```

Then restart the uvicorn server. The script clears existing case records and retrains both models from scratch.

---

## Architecture Reference

See [ARCHITECTURE.txt](ARCHITECTURE.txt) for detailed pipeline diagrams, data flow, and design decision rationale.
