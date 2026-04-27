"""
mock_cost_data.py
-----------------
Generates realistic synthetic AWS cost data for local development
and portfolio demonstration — no real AWS account required.

Set MOCK_MODE=true in .env to activate.
"""

import random
from datetime import date, timedelta

import numpy as np
import pandas as pd

random.seed(42)
np.random.seed(42)

# AWS services to simulate with realistic monthly baseline costs (USD)
SERVICE_BASELINES = {
    "Amazon EC2":           {"mean": 320.0,  "std": 45.0},
    "Amazon S3":            {"mean": 28.0,   "std": 5.0},
    "Amazon RDS":           {"mean": 180.0,  "std": 20.0},
    "AWS Lambda":           {"mean": 12.0,   "std": 3.0},
    "Amazon CloudFront":    {"mean": 55.0,   "std": 8.0},
    "Amazon DynamoDB":      {"mean": 40.0,   "std": 6.0},
    "AWS Glue":             {"mean": 75.0,   "std": 12.0},
    "Amazon Athena":        {"mean": 18.0,   "std": 4.0},
    "Amazon SNS":           {"mean": 5.0,    "std": 1.0},
    "AWS CloudWatch":       {"mean": 22.0,   "std": 3.5},
}

REGIONS = ["us-east-1", "eu-west-2", "ap-southeast-1"]
ACCOUNT_ID = "123456789012"


def _inject_anomalies(df: pd.DataFrame, anomaly_rate: float = 0.03) -> pd.DataFrame:
    """Randomly spike some records to create detectable anomalies."""
    n_anomalies = max(1, int(len(df) * anomaly_rate))
    anomaly_indices = np.random.choice(df.index, size=n_anomalies, replace=False)
    for idx in anomaly_indices:
        spike_factor = np.random.uniform(3.5, 8.0)  # 3.5–8x cost spike
        df.loc[idx, "unblended_cost"] *= spike_factor
    return df


def generate_mock_cost_data(
    start_date: date,
    end_date: date,
) -> list[dict]:
    """
    Generate daily cost records for every service between start_date and end_date.

    Args:
        start_date: First date (inclusive).
        end_date:   Last date (exclusive).

    Returns:
        List of raw cost record dicts matching the CostRecord schema.
    """
    days = (end_date - start_date).days
    date_range = [start_date + timedelta(days=i) for i in range(days)]
    region = random.choice(REGIONS)

    records = []
    for d in date_range:
        for service, params in SERVICE_BASELINES.items():
            daily_cost = max(
                0.0,
                np.random.normal(
                    loc=params["mean"] / 30,   # monthly → daily
                    scale=params["std"] / 30,
                ),
            )
            records.append(
                {
                    "date": d.isoformat(),
                    "service": service,
                    "region": region,
                    "linked_account_id": ACCOUNT_ID,
                    "unblended_cost": round(daily_cost, 6),
                    "usage_quantity": round(daily_cost * random.uniform(10, 500), 2),
                    "currency": "USD",
                }
            )

    df = pd.DataFrame(records)
    df = _inject_anomalies(df)
    return df.to_dict(orient="records")
