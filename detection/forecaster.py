"""
forecaster.py
-------------
Spend forecasting for FinOps Sentinel.

Uses linear regression on the trailing 30-day cost trend per service
to project spend 30 days forward. If the forecast exceeds a configured
budget threshold, a budget-trajectory alert is triggered (distinct from
anomaly alerts).
"""

import logging
import os
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

FORECAST_HORIZON_DAYS = 30
TRAILING_WINDOW_DAYS = 30
BUDGET_ALERT_THRESHOLD_USD = float(os.getenv("BUDGET_ALERT_THRESHOLD_USD", "1000.0"))


@dataclass
class ForecastResult:
    """30-day spend forecast for a single AWS service."""
    service: str
    forecast_start_date: str
    forecast_end_date: str
    projected_total_cost: float
    daily_projections: list[dict]  # [{date: str, projected_cost: float}]
    will_exceed_budget: bool
    budget_threshold: float
    r_squared: float  # model fit quality


def forecast_service(
    service: str,
    cost_series: pd.Series,
    dates: pd.Series,
    budget_threshold: float = BUDGET_ALERT_THRESHOLD_USD,
) -> Optional[ForecastResult]:
    """
    Fit a linear regression model on trailing costs and forecast forward.

    Args:
        service:          AWS service name.
        cost_series:      Daily cost values (ascending date order).
        dates:            Corresponding dates as a pandas Series.
        budget_threshold: Monthly budget limit in USD.

    Returns:
        ForecastResult or None if insufficient data.
    """
    if len(cost_series) < 14:
        logger.warning(f"Insufficient data for {service} forecast (need ≥14 days).")
        return None

    # Use trailing window
    recent_costs = cost_series.tail(TRAILING_WINDOW_DAYS).values
    X = np.arange(len(recent_costs)).reshape(-1, 1)
    y = recent_costs

    model = LinearRegression()
    model.fit(X, y)
    r_squared = model.score(X, y)

    # Forecast forward
    last_date = pd.to_datetime(dates.iloc[-1]).date()
    future_X = np.arange(len(recent_costs), len(recent_costs) + FORECAST_HORIZON_DAYS).reshape(-1, 1)
    future_costs = model.predict(future_X)
    future_costs = np.maximum(future_costs, 0.0)  # no negative costs

    daily_projections = [
        {
            "date": (last_date + timedelta(days=i + 1)).isoformat(),
            "projected_cost": round(float(c), 6),
        }
        for i, c in enumerate(future_costs)
    ]

    projected_total = float(future_costs.sum())
    will_exceed = projected_total > budget_threshold

    return ForecastResult(
        service=service,
        forecast_start_date=(last_date + timedelta(days=1)).isoformat(),
        forecast_end_date=(last_date + timedelta(days=FORECAST_HORIZON_DAYS)).isoformat(),
        projected_total_cost=round(projected_total, 2),
        daily_projections=daily_projections,
        will_exceed_budget=will_exceed,
        budget_threshold=budget_threshold,
        r_squared=round(r_squared, 4),
    )


def run_forecasts(df: pd.DataFrame) -> list[ForecastResult]:
    """
    Run spend forecasts for all services in the cost DataFrame.

    Args:
        df: DataFrame with [date, service, unblended_cost] columns.

    Returns:
        List of ForecastResult, one per service.
    """
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date")

    results = []
    for service, group in df.groupby("service"):
        group = group.sort_values("date").reset_index(drop=True)
        result = forecast_service(
            service=service,
            cost_series=group["unblended_cost"],
            dates=group["date"],
        )
        if result:
            results.append(result)
            if result.will_exceed_budget:
                logger.warning(
                    f"Budget trajectory alert: {service} projected at "
                    f"${result.projected_total_cost:.2f} over next 30 days "
                    f"(threshold: ${result.budget_threshold:.2f})"
                )

    logger.info(f"Forecasts generated for {len(results)} services.")
    return results
