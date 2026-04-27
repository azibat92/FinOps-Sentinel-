"""
models.py
---------
SQLAlchemy models for the PostgreSQL cost history store.
"""

import os
from datetime import date, datetime
from sqlalchemy import create_engine, Column, Integer, String, Float, Date, DateTime, Boolean, UniqueConstraint
from sqlalchemy.orm import declarative_base, sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://finops:password@localhost:5432/finops_sentinel")

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class DailyCost(Base):
    __tablename__ = "daily_cost_by_service"

    id = Column(Integer, primary_key=True, index=True)
    date = Column(Date, nullable=False, index=True)
    service = Column(String, nullable=False, index=True)
    region = Column(String, nullable=False)
    linked_account_id = Column(String, nullable=False)
    unblended_cost = Column(Float, nullable=False)
    usage_quantity = Column(Float, nullable=False)
    currency = Column(String, default="USD")

    __table_args__ = (
        UniqueConstraint('date', 'service', 'region', 'linked_account_id', name='uix_daily_cost'),
    )


class CostAnomaly(Base):
    __tablename__ = "cost_anomalies"

    id = Column(Integer, primary_key=True, index=True)
    date = Column(Date, nullable=False, index=True)
    service = Column(String, nullable=False, index=True)
    unblended_cost = Column(Float, nullable=False)
    rolling_mean = Column(Float, nullable=False)
    rolling_std = Column(Float, nullable=False)
    z_score = Column(Float, nullable=False)
    severity = Column(String, nullable=False)  # LOW, MEDIUM, HIGH
    detected_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint('date', 'service', name='uix_cost_anomaly'),
    )


class AlertLog(Base):
    __tablename__ = "alert_log"

    id = Column(Integer, primary_key=True, index=True)
    alert_type = Column(String, nullable=False)  # ANOMALY, BUDGET
    service = Column(String, nullable=False)
    severity = Column(String, nullable=True)
    channel = Column(String, nullable=False)  # SLACK, SNS
    status = Column(String, nullable=False)  # SUCCESS, FAILED
    sent_at = Column(DateTime, default=datetime.utcnow)


def init_db():
    """Create all tables."""
    Base.metadata.create_all(bind=engine)
    print("Database tables created.")


if __name__ == "__main__":
    import sys
    if "--init" in sys.argv:
        init_db()
