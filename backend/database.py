"""
database.py — SQLAlchemy models and session factory for SQLite persistence.

Schema:
  cases       — the CBR case base
  predictions — audit log of every decision made
  meta        — numeric feature ranges used for normalization
"""
import json
from datetime import datetime

from sqlalchemy import (
    Column, String, Float, Text, DateTime, Integer, create_engine
)
from sqlalchemy.orm import declarative_base, sessionmaker

from config import DB_PATH

DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# ── ORM Models ────────────────────────────────────────────────────────────────

class CaseRecord(Base):
    """
    Persistent storage for one CBR case.

    A case = structured problem description + solution + real-world outcome.
    We keep JSON blobs so the human-readable structure is never lost.
    """
    __tablename__ = "cases"

    id                 = Column(String,  primary_key=True)
    problem_json       = Column(Text,    nullable=False)   # human-readable features
    solution_json      = Column(Text,    nullable=False)   # decision + confidence
    outcome_json       = Column(Text,    nullable=False)   # ground-truth info
    processed_json     = Column(Text,    nullable=True)    # normalised numeric features
    source             = Column(String,  default="historical")
    created_at         = Column(DateTime, default=datetime.utcnow)


class PredictionRecord(Base):
    """Audit log — every request + full reasoning trace is stored here."""
    __tablename__ = "predictions"

    id             = Column(String,  primary_key=True)
    input_json     = Column(Text,    nullable=False)
    trace_json     = Column(Text,    nullable=False)   # full decision trace
    final_decision = Column(String,  nullable=False)
    confidence     = Column(Float,   nullable=False)
    created_at     = Column(DateTime, default=datetime.utcnow)


class MetaRecord(Base):
    """Stores min/max of numeric features for similarity normalisation."""
    __tablename__ = "meta"

    feature   = Column(String, primary_key=True)
    min_val   = Column(Float,  nullable=False)
    max_val   = Column(Float,  nullable=False)


def init_db():
    """Create all tables (idempotent)."""
    Base.metadata.create_all(bind=engine)


def get_db():
    """FastAPI dependency: yields a database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ── Helpers ───────────────────────────────────────────────────────────────────

def load_numeric_ranges(db) -> dict:
    """Load stored numeric ranges into a dict {feature: (min, max)}."""
    rows = db.query(MetaRecord).all()
    return {r.feature: (r.min_val, r.max_val) for r in rows}
