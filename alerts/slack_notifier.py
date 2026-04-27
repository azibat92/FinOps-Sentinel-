"""
slack_notifier.py
-----------------
Sends rich Slack messages for detected anomalies and budget trajectory alerts.
"""

import json
import logging
import os
import requests
from typing import Optional

logger = logging.getLogger(__name__)

SLACK_WEBHOOK_URL = os.getenv("SLACK_WEBHOOK_URL")

# Emojis for severity
SEVERITY_EMOJI = {
    "LOW": "🟡",
    "MEDIUM": "🟠",
    "HIGH": "🔴",
}


def send_anomaly_alert(
    service: str,
    date_str: str,
    cost: float,
    rolling_mean: float,
    z_score: float,
    severity: str,
    dashboard_url: str = "http://localhost:8501"
) -> bool:
    """Send a Slack alert for a detected spend anomaly."""
    if not SLACK_WEBHOOK_URL:
        logger.warning("SLACK_WEBHOOK_URL not set. Skipping Slack alert.")
        return False

    emoji = SEVERITY_EMOJI.get(severity, "🚨")
    deviation_pct = ((cost - rolling_mean) / rolling_mean) * 100 if rolling_mean > 0 else 0.0
    sign = "+" if deviation_pct >= 0 else ""

    blocks = [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": f"{emoji} [{severity}] Cost Anomaly Detected — {service}",
                "emoji": True
            }
        },
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Service:*\n{service}"},
                {"type": "mrkdwn", "text": f"*Date:*\n{date_str}"},
                {"type": "mrkdwn", "text": f"*Today's Cost:*\n${cost:,.2f}"},
                {"type": "mrkdwn", "text": f"*30d Average:*\n${rolling_mean:,.2f}"},
                {"type": "mrkdwn", "text": f"*Deviation:*\n{sign}{deviation_pct:,.1f}%"},
                {"type": "mrkdwn", "text": f"*Z-Score:*\n{z_score:.2f}"}
            ]
        },
        {
            "type": "actions",
            "elements": [
                {
                    "type": "button",
                    "text": {"type": "plain_text", "text": "View Dashboard"},
                    "url": dashboard_url,
                    "action_id": "button-action"
                }
            ]
        }
    ]

    try:
        response = requests.post(
            SLACK_WEBHOOK_URL,
            json={"blocks": blocks},
            headers={"Content-Type": "application/json"}
        )
        response.raise_for_status()
        logger.info(f"Sent Slack anomaly alert for {service} ({severity})")
        return True
    except Exception as e:
        logger.error(f"Failed to send Slack alert: {e}")
        return False


def send_budget_alert(
    service: str,
    projected_cost: float,
    budget_threshold: float,
    forecast_end_date: str,
    dashboard_url: str = "http://localhost:8501"
) -> bool:
    """Send a Slack alert when a service is projected to exceed its budget."""
    if not SLACK_WEBHOOK_URL:
        return False

    blocks = [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": f"📈 Budget Trajectory Alert — {service}",
                "emoji": True
            }
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"*{service}* is projected to exceed its budget threshold of *${budget_threshold:,.2f}* by *{forecast_end_date}*.\n\n"
                        f"*Projected 30-Day Spend:* ${projected_cost:,.2f}"
            }
        },
        {
            "type": "actions",
            "elements": [
                {
                    "type": "button",
                    "text": {"type": "plain_text", "text": "View Dashboard"},
                    "url": dashboard_url,
                    "action_id": "button-action"
                }
            ]
        }
    ]

    try:
        response = requests.post(
            SLACK_WEBHOOK_URL,
            json={"blocks": blocks},
            headers={"Content-Type": "application/json"}
        )
        response.raise_for_status()
        logger.info(f"Sent Slack budget alert for {service}")
        return True
    except Exception as e:
        logger.error(f"Failed to send Slack alert: {e}")
        return False
