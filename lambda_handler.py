"""
lambda_handler.py
-----------------
Entry point for AWS Lambda execution of FinOps Sentinel.
Orchestrates ingestion, anomaly detection, forecasting, alerting, and DB storage.
"""

import logging
from datetime import date, timedelta
import pandas as pd

from database.models import SessionLocal
from database.queries import upsert_cost_records, get_cost_dataframe, upsert_anomalies, log_alert
from ingestion.cost_explorer_client import run_daily_ingestion
from detection.anomaly_detector import detect_anomalies
from detection.forecaster import run_forecasts
from alerts.slack_notifier import send_anomaly_alert, send_budget_alert
from alerts.sns_notifier import send_sns_anomaly_alert

logger = logging.getLogger()
logger.setLevel(logging.INFO)


def handler(event, context):
    """AWS Lambda handler."""
    logger.info("Starting FinOps Sentinel daily run.")
    db = SessionLocal()
    
    try:
        # 1. Ingest yesterday's data
        target_date = date.today() - timedelta(days=1)
        records = run_daily_ingestion(target_date)
        upsert_cost_records(db, records)
        logger.info(f"Ingested {len(records)} records for {target_date}.")

        # 2. Pull last 30 days for analysis
        start_date = target_date - timedelta(days=30)
        df = get_cost_dataframe(db, start_date, target_date)
        
        if df.empty:
            logger.warning("No data returned from DB for analysis.")
            return {"statusCode": 200, "body": "No data to analyze."}

        # 3. Anomaly Detection
        anomalies = detect_anomalies(df)
        upsert_anomalies(db, anomalies)
        
        flagged = [a for a in anomalies if a.is_anomaly and a.date == str(target_date)]
        
        for anomaly in flagged:
            # Slack alert
            success = send_anomaly_alert(
                service=anomaly.service,
                date_str=anomaly.date,
                cost=anomaly.unblended_cost,
                rolling_mean=anomaly.rolling_mean,
                z_score=anomaly.z_score,
                severity=anomaly.anomaly_severity
            )
            status = "SUCCESS" if success else "FAILED"
            log_alert(db, "ANOMALY", anomaly.service, anomaly.anomaly_severity, "SLACK", status)
            
            # SNS alert for higher severities
            if anomaly.anomaly_severity in ("MEDIUM", "HIGH"):
                sns_success = send_sns_anomaly_alert(
                    service=anomaly.service,
                    date_str=anomaly.date,
                    cost=anomaly.unblended_cost,
                    rolling_mean=anomaly.rolling_mean,
                    z_score=anomaly.z_score,
                    severity=anomaly.anomaly_severity
                )
                status = "SUCCESS" if sns_success else "FAILED"
                log_alert(db, "ANOMALY", anomaly.service, anomaly.anomaly_severity, "SNS", status)

        # 4. Forecasting & Budget Alerts
        forecasts = run_forecasts(df)
        for fc in forecasts:
            if fc.will_exceed_budget:
                success = send_budget_alert(
                    service=fc.service,
                    projected_cost=fc.projected_total_cost,
                    budget_threshold=fc.budget_threshold,
                    forecast_end_date=fc.forecast_end_date
                )
                status = "SUCCESS" if success else "FAILED"
                log_alert(db, "BUDGET", fc.service, "HIGH", "SLACK", status)

        logger.info("FinOps Sentinel run completed successfully.")
        return {"statusCode": 200, "body": "Success"}

    except Exception as e:
        logger.exception(f"Error during FinOps Sentinel run: {e}")
        raise
    finally:
        db.close()
