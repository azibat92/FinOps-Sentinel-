"""
sns_notifier.py
---------------
Sends email notifications via AWS SNS for HIGH/MEDIUM severity anomalies.
"""

import json
import logging
import os
import boto3

logger = logging.getLogger(__name__)

SNS_TOPIC_ARN = os.getenv("SNS_TOPIC_ARN")
AWS_REGION = os.getenv("AWS_DEFAULT_REGION", "us-east-1")


def _get_sns_client():
    return boto3.client("sns", region_name=AWS_REGION)


def send_sns_anomaly_alert(
    service: str,
    date_str: str,
    cost: float,
    rolling_mean: float,
    z_score: float,
    severity: str,
) -> bool:
    """Publish a cost anomaly alert to an SNS topic."""
    if not SNS_TOPIC_ARN:
        logger.warning("SNS_TOPIC_ARN not set. Skipping SNS alert.")
        return False
        
    if severity == "LOW":
        # Don't spam emails for LOW severity
        return False

    deviation_pct = ((cost - rolling_mean) / rolling_mean) * 100 if rolling_mean > 0 else 0.0
    sign = "+" if deviation_pct >= 0 else ""

    subject = f"[FinOps Sentinel] {severity} Anomaly: {service} (+{deviation_pct:.1f}%)"
    
    message = (
        f"FinOps Sentinel detected a {severity} severity cost anomaly.\n\n"
        f"Service: {service}\n"
        f"Date: {date_str}\n"
        f"Cost: ${cost:.2f}\n"
        f"30-Day Average: ${rolling_mean:.2f}\n"
        f"Deviation: {sign}{deviation_pct:.1f}%\n"
        f"Z-Score: {z_score:.2f}\n\n"
        f"Please check the FinOps Sentinel dashboard for details."
    )

    try:
        client = _get_sns_client()
        client.publish(
            TopicArn=SNS_TOPIC_ARN,
            Subject=subject[:100],  # SNS subject limit is 100 chars
            Message=message
        )
        logger.info(f"Published SNS anomaly alert for {service} ({severity})")
        return True
    except Exception as e:
        logger.error(f"Failed to publish SNS alert: {e}")
        return False
