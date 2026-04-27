"""
queries.py
----------
Database access operations for FinOps Sentinel.
"""

from datetime import date
from typing import List, Dict, Any
import pandas as pd
from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import insert

from database.models import SessionLocal, DailyCost, CostAnomaly, AlertLog
from ingestion.schema import CostRecord
from detection.anomaly_detector import AnomalyResult


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def upsert_cost_records(db: Session, records: List[CostRecord]) -> int:
    """Insert or update daily cost records."""
    if not records:
        return 0

    values = [
        {
            "date": r.date,
            "service": r.service,
            "region": r.region,
            "linked_account_id": r.linked_account_id,
            "unblended_cost": r.unblended_cost,
            "usage_quantity": r.usage_quantity,
            "currency": r.currency
        }
        for r in records
    ]

    stmt = insert(DailyCost).values(values)
    stmt = stmt.on_conflict_do_update(
        constraint='uix_daily_cost',
        set_={
            "unblended_cost": stmt.excluded.unblended_cost,
            "usage_quantity": stmt.excluded.usage_quantity,
        }
    )
    
    db.execute(stmt)
    db.commit()
    return len(values)


def get_cost_dataframe(db: Session, start_date: date, end_date: date) -> pd.DataFrame:
    """Retrieve cost data as a Pandas DataFrame for analysis."""
    query = db.query(
        DailyCost.date,
        DailyCost.service,
        DailyCost.region,
        DailyCost.unblended_cost
    ).filter(
        DailyCost.date >= start_date,
        DailyCost.date <= end_date
    ).statement
    
    return pd.read_sql(query, db.bind)


def upsert_anomalies(db: Session, anomalies: List[AnomalyResult]) -> int:
    """Store detected anomalies."""
    flagged = [a for a in anomalies if a.is_anomaly]
    if not flagged:
        return 0

    values = [
        {
            "date": a.date,
            "service": a.service,
            "unblended_cost": a.unblended_cost,
            "rolling_mean": a.rolling_mean,
            "rolling_std": a.rolling_std,
            "z_score": a.z_score,
            "severity": a.anomaly_severity
        }
        for a in flagged
    ]

    stmt = insert(CostAnomaly).values(values)
    stmt = stmt.on_conflict_do_update(
        constraint='uix_cost_anomaly',
        set_={
            "unblended_cost": stmt.excluded.unblended_cost,
            "rolling_mean": stmt.excluded.rolling_mean,
            "rolling_std": stmt.excluded.rolling_std,
            "z_score": stmt.excluded.z_score,
            "severity": stmt.excluded.severity,
            "detected_at": pd.Timestamp.utcnow()
        }
    )
    
    db.execute(stmt)
    db.commit()
    return len(values)


def log_alert(db: Session, alert_type: str, service: str, severity: str, channel: str, status: str):
    """Record that an alert was sent."""
    alert = AlertLog(
        alert_type=alert_type,
        service=service,
        severity=severity,
        channel=channel,
        status=status
    )
    db.add(alert)
    db.commit()
