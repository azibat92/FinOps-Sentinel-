"""
anomaly_detector.py
-------------------
Z-score based anomaly detection for AWS service spend.

For each service, computes a rolling 30-day cost baseline and flags
any day where the absolute z-score exceeds the configured threshold.

Severity classification:
  |z| 2.5 – 3.5  →  LOW
  |z| 3.5 – 5.0  →  MEDIUM
  |z| > 5.0      →  HIGH
"""

import logging
import os
from dataclasses import dataclass
from typing import Optional

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# Configurable via environment or threshold_config.yaml
Z_SCORE_THRESHOLD = float(os.getenv("Z_SCORE_THRESHOLD", "2.5"))
ROLLING_WINDOW_DAYS = 30


@dataclass
class AnomalyResult:
    """Output of the anomaly detector for a single service-day."""
    date: str
    service: str
    region: str
    unblended_cost: float
    rolling_mean: float
    rolling_std: float
    z_score: float
    is_anomaly: bool
    anomaly_severity: Optional[str]  # None | "LOW" | "MEDIUM" | "HIGH"
    cost_delta_1d: Optional[float]


def _classify_severity(abs_z: float) -> Optional[str]:
    """Map absolute z-score to severity tier."""
    if abs_z < Z_SCORE_THRESHOLD:
        return None
    if abs_z < 3.5:
        return "LOW"
    if abs_z < 5.0:
        return "MEDIUM"
    return "HIGH"


def compute_z_scores(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute rolling z-scores for each service.

    Args:
        df: DataFrame with columns [date, service, region, unblended_cost].
            Must be sorted by date ascending within each service group.

    Returns:
        DataFrame with additional columns:
            rolling_mean, rolling_std, z_score, is_anomaly, anomaly_severity,
            cost_delta_1d
    """
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values(["service", "date"]).reset_index(drop=True)

    results = []
    for service, group in df.groupby("service"):
        group = group.copy().reset_index(drop=True)
        costs = group["unblended_cost"]

        # Rolling stats (min_periods=7 to avoid noise in first week)
        rolling_mean = costs.rolling(ROLLING_WINDOW_DAYS, min_periods=7).mean()
        rolling_std = costs.rolling(ROLLING_WINDOW_DAYS, min_periods=7).std()

        group["rolling_mean"] = rolling_mean
        group["rolling_std"] = rolling_std
        group["z_score"] = np.where(
            rolling_std > 0,
            (costs - rolling_mean) / rolling_std,
            0.0,
        )
        group["cost_delta_1d"] = costs.diff()

        group["is_anomaly"] = group["z_score"].abs() >= Z_SCORE_THRESHOLD
        group["anomaly_severity"] = group["z_score"].abs().apply(_classify_severity)

        results.append(group)

    return pd.concat(results, ignore_index=True)


def detect_anomalies(df: pd.DataFrame) -> list[AnomalyResult]:
    """
    Run anomaly detection on a cost DataFrame.

    Args:
        df: Raw cost records with at minimum [date, service, region, unblended_cost].

    Returns:
        List of AnomalyResult — one per (date, service) combination.
    """
    enriched = compute_z_scores(df)

    anomalies = []
    for _, row in enriched.iterrows():
        result = AnomalyResult(
            date=str(row["date"].date()),
            service=row["service"],
            region=row.get("region", "global"),
            unblended_cost=row["unblended_cost"],
            rolling_mean=round(row["rolling_mean"], 6) if pd.notna(row["rolling_mean"]) else 0.0,
            rolling_std=round(row["rolling_std"], 6) if pd.notna(row["rolling_std"]) else 0.0,
            z_score=round(row["z_score"], 4),
            is_anomaly=bool(row["is_anomaly"]),
            anomaly_severity=row["anomaly_severity"],
            cost_delta_1d=round(row["cost_delta_1d"], 6) if pd.notna(row["cost_delta_1d"]) else None,
        )
        anomalies.append(result)

    flagged = [a for a in anomalies if a.is_anomaly]
    logger.info(f"Detected {len(flagged)} anomalies from {len(anomalies)} records.")
    return anomalies
