"""
app.py
------
Streamlit dashboard for FinOps Sentinel.
Provides an interactive view of cloud costs, anomalies, and forecasts.
"""

import os
import sys
from datetime import date, timedelta
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

# Add project root to path so we can import modules
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from database.models import SessionLocal
from database.queries import get_cost_dataframe
from detection.anomaly_detector import compute_z_scores
from detection.forecaster import run_forecasts
from detection.threshold_config import service_budgets

st.set_page_config(
    page_title="FinOps Sentinel",
    page_icon="🛡️",
    layout="wide"
)

# --- Data Loading ---

@st.cache_data(ttl=3600)
def load_data(days: int = 90) -> pd.DataFrame:
    """Load recent cost data from DB and compute anomalies."""
    end_date = date.today()
    start_date = end_date - timedelta(days=days)
    
    db = SessionLocal()
    try:
        df = get_cost_dataframe(db, start_date, end_date)
        if df.empty:
            return df
            
        # Re-run anomaly detection on the fly for the dashboard
        return compute_z_scores(df)
    finally:
        db.close()

# --- UI ---

st.title("🛡️ FinOps Sentinel")
st.markdown("Cloud Cost Intelligence and Anomaly Detection")

df = load_data()

if df.empty:
    st.warning("No cost data found in the database. Run the ingestion pipeline first.")
    st.stop()

# --- Sidebar ---

st.sidebar.header("Filters")
services = sorted(df["service"].unique())
selected_service = st.sidebar.selectbox("Select Service", ["All Services"] + list(services))

date_range = st.sidebar.slider(
    "Date Range",
    min_value=df["date"].min().date(),
    max_value=df["date"].max().date(),
    value=(df["date"].max().date() - timedelta(days=30), df["date"].max().date())
)

# --- Main Content ---

filtered_df = df[
    (df["date"].dt.date >= date_range[0]) & 
    (df["date"].dt.date <= date_range[1])
]

if selected_service != "All Services":
    filtered_df = filtered_df[filtered_df["service"] == selected_service]

# Top level KPIs
col1, col2, col3, col4 = st.columns(4)
total_spend = filtered_df["unblended_cost"].sum()
anomalies_count = filtered_df["is_anomaly"].sum()

with col1:
    st.metric("Total Spend (Selected Period)", f"${total_spend:,.2f}")
with col2:
    st.metric("Detected Anomalies", int(anomalies_count))

# Cost Trend Chart
st.subheader("Daily Cost Trend")
if selected_service == "All Services":
    # Stacked bar for all services
    fig = px.bar(
        filtered_df, 
        x="date", 
        y="unblended_cost", 
        color="service",
        title="Daily AWS Spend by Service"
    )
else:
    # Line chart with anomaly scatter overlay for single service
    fig = go.Figure()
    
    # Base line
    fig.add_trace(go.Scatter(
        x=filtered_df["date"],
        y=filtered_df["unblended_cost"],
        mode="lines",
        name="Actual Cost",
        line=dict(color="blue")
    ))
    
    # Rolling mean
    fig.add_trace(go.Scatter(
        x=filtered_df["date"],
        y=filtered_df["rolling_mean"],
        mode="lines",
        name="30d Average",
        line=dict(color="gray", dash="dash")
    ))
    
    # Anomalies
    anomalies = filtered_df[filtered_df["is_anomaly"]]
    if not anomalies.empty:
        fig.add_trace(go.Scatter(
            x=anomalies["date"],
            y=anomalies["unblended_cost"],
            mode="markers",
            name="Anomaly",
            marker=dict(color="red", size=10, symbol="x")
        ))
        
    fig.update_layout(title=f"Cost Trend & Anomalies: {selected_service}")

st.plotly_chart(fig, use_container_width=True)

# Anomalies Table
if anomalies_count > 0:
    st.subheader("Detected Anomalies")
    anomaly_view = filtered_df[filtered_df["is_anomaly"]].copy()
    anomaly_view["date"] = anomaly_view["date"].dt.date
    anomaly_view["deviation_pct"] = ((anomaly_view["unblended_cost"] - anomaly_view["rolling_mean"]) / anomaly_view["rolling_mean"] * 100)
    
    display_cols = ["date", "service", "unblended_cost", "rolling_mean", "deviation_pct", "z_score", "anomaly_severity"]
    st.dataframe(
        anomaly_view[display_cols].sort_values("date", ascending=False)
        .style.format({
            "unblended_cost": "${:.2f}",
            "rolling_mean": "${:.2f}",
            "deviation_pct": "{:.1f}%",
            "z_score": "{:.2f}"
        })
    )

# Forecast Section
if selected_service != "All Services":
    st.subheader("30-Day Forecast")
    
    forecasts = run_forecasts(df[df["service"] == selected_service])
    if forecasts:
        fc = forecasts[0]
        
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Projected 30-Day Spend", f"${fc.projected_total_cost:,.2f}")
        with col2:
            st.metric("Budget Threshold", f"${fc.budget_threshold:,.2f}")
        with col3:
            status = "🔴 Exceeds Budget" if fc.will_exceed_budget else "🟢 Under Budget"
            st.metric("Trajectory Status", status)
            
        # Draw forecast chart
        fc_df = pd.DataFrame(fc.daily_projections)
        
        fig2 = go.Figure()
        fig2.add_trace(go.Scatter(
            x=filtered_df["date"].tail(30),
            y=filtered_df["unblended_cost"].tail(30),
            name="Recent Actuals"
        ))
        fig2.add_trace(go.Scatter(
            x=fc_df["date"],
            y=fc_df["projected_cost"],
            name="Forecast",
            line=dict(dash="dot")
        ))
        st.plotly_chart(fig2, use_container_width=True)
