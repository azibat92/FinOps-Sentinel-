"""
cost_explorer_client.py
-----------------------
Pulls daily cost data from the AWS Cost Explorer API using boto3.

Supports two modes:
  - LIVE: real Cost Explorer API (requires AWS credentials + Cost Explorer enabled)
  - MOCK: uses mock_cost_data.py (set MOCK_MODE=true in .env)

Output: list of CostRecord dicts written to PostgreSQL via database/queries.py
"""

import logging
import os
from datetime import date, timedelta
from typing import Optional

import boto3
from dotenv import load_dotenv

from ingestion.schema import CostRecord, validate_cost_records
from ingestion.mock_cost_data import generate_mock_cost_data

load_dotenv()

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

MOCK_MODE = os.getenv("MOCK_MODE", "false").lower() == "true"
AWS_REGION = os.getenv("AWS_DEFAULT_REGION", "us-east-1")
ACCOUNT_ID = os.getenv("AWS_ACCOUNT_ID", "")


def _get_cost_explorer_client():
    """Return a boto3 Cost Explorer client."""
    return boto3.client("ce", region_name=AWS_REGION)


def fetch_daily_costs(
    start_date: date,
    end_date: date,
    granularity: str = "DAILY",
) -> list[dict]:
    """
    Fetch cost breakdown from Cost Explorer API.

    Args:
        start_date: Start of the query range (inclusive).
        end_date:   End of the query range (exclusive — CE API convention).
        granularity: DAILY or MONTHLY.

    Returns:
        List of raw cost records as dicts.
    """
    if MOCK_MODE:
        logger.info("MOCK_MODE=true — returning synthetic cost data.")
        return generate_mock_cost_data(start_date=start_date, end_date=end_date)

    client = _get_cost_explorer_client()

    response = client.get_cost_and_usage(
        TimePeriod={
            "Start": start_date.isoformat(),
            "End": end_date.isoformat(),
        },
        Granularity=granularity,
        GroupBy=[
            {"Type": "DIMENSION", "Key": "SERVICE"},
            {"Type": "DIMENSION", "Key": "REGION"},
        ],
        Metrics=["UnblendedCost", "UsageQuantity"],
    )

    records = []
    for period in response.get("ResultsByTime", []):
        period_start = period["TimePeriod"]["Start"]
        for group in period.get("Groups", []):
            service = group["Keys"][0]
            region = group["Keys"][1] if len(group["Keys"]) > 1 else "global"
            unblended_cost = float(group["Metrics"]["UnblendedCost"]["Amount"])
            usage_quantity = float(group["Metrics"]["UsageQuantity"]["Amount"])
            currency = group["Metrics"]["UnblendedCost"]["Unit"]

            records.append(
                {
                    "date": period_start,
                    "service": service,
                    "region": region,
                    "linked_account_id": ACCOUNT_ID,
                    "unblended_cost": round(unblended_cost, 6),
                    "usage_quantity": round(usage_quantity, 6),
                    "currency": currency,
                }
            )

    logger.info(f"Fetched {len(records)} cost records from Cost Explorer.")
    return records


def run_daily_ingestion(target_date: Optional[date] = None) -> list[dict]:
    """
    Pull yesterday's cost data (default) or a specific date.
    Computes cost_delta_1d after loading from DB.
    """
    if target_date is None:
        target_date = date.today() - timedelta(days=1)

    end_date = target_date + timedelta(days=1)  # CE end is exclusive
    raw_records = fetch_daily_costs(start_date=target_date, end_date=end_date)
    validated = validate_cost_records(raw_records)
    logger.info(f"Validated {len(validated)} records for {target_date}.")
    return validated


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Run FinOps Sentinel ingestion")
    parser.add_argument("--backfill-days", type=int, default=1, help="Days to backfill")
    args = parser.parse_args()

    today = date.today()
    for i in range(args.backfill_days, 0, -1):
        target = today - timedelta(days=i)
        records = run_daily_ingestion(target_date=target)
        print(f"{target}: {len(records)} records ingested")
