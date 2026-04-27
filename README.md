# FinOps Sentinel: Cloud Cost Intelligence System

**Automated cloud expenditure monitoring, anomaly detection, and predictive budget forecasting.**

## Executive Summary
FinOps Sentinel is a proactive cloud cost monitoring and anomaly detection platform. By extracting daily billing metrics from the AWS Cost Explorer API, it identifies spend anomalies utilizing z-score statistical analysis. The system orchestrates real-time notifications via Slack and AWS SNS, maintains a persistent PostgreSQL cost history database, and visualizes financial intelligence through a Streamlit dashboard, bridging the gap between engineering operations and financial governance.

## Architecture Diagram

```mermaid
graph TD
    A[AWS Cost Explorer API] -->|boto3 / Daily Pull| B[AWS Lambda <br> Ingestion Engine]
    B --> C[(PostgreSQL <br> Cost History Store)]
    C --> D[Anomaly Detection Engine <br> Python / Pandas]
    D --> E{Severity Assessment}
    
    E -->|Low / Medium / High| F[Slack Webhook]
    E -->|Medium / High| G[AWS SNS <br> Email Alerts]
    
    D --> C
    
    H[Streamlit Dashboard] --- C
    
    I[GitHub Actions] -->|CI/CD| B
    
    classDef aws fill:#FF9900,stroke:#232F3E,stroke-width:2px,color:white;
    classDef db fill:#336791,stroke:#232F3E,stroke-width:2px,color:white;
    classDef compute fill:#3F8624,stroke:#232F3E,stroke-width:2px,color:white;
    classDef external fill:#4A154B,stroke:#333,stroke-width:2px,color:white;
    class A,B,G aws;
    class C db;
    class D,H compute;
    class F external;
```

## Problem Statement
Engineering teams frequently lack real-time visibility into cloud expenditure, often discovering budget overruns only post-billing cycle. Traditional monitoring lacks automated mechanisms to identify when service consumption deviates from historical baselines. FinOps Sentinel mitigates this operational blind spot by continuously monitoring expenditure patterns, detecting anomalies in near real-time, and presenting actionable insights to both engineering and finance stakeholders.

## Anomaly Detection Methodology
The system employs a **z-score statistical model** over a rolling 30-day window to evaluate AWS service spend:

```math
z = (C_{today} - \mu_{30d}) / \sigma_{30d}
```

Expenditure is flagged as anomalous when the absolute z-score exceeds 2.5 standard deviations. This methodology dynamically adapts to shifting baseline spend patterns without necessitating complex machine learning model retraining.

**Severity Tiers:**
- **Low** (2.5 ≤ |z| < 3.5): Informational Slack notification.
- **Medium** (3.5 ≤ |z| < 5.0): Slack notification and AWS SNS email dispatch.
- **High** (|z| ≥ 5.0): Critical alerts integrated with paging systems (e.g., PagerDuty).

## Core Capabilities
- **Automated Data Ingestion**: Daily extraction of granular cost data (by service, region, linked account) via AWS Cost Explorer.
- **Statistical Anomaly Detection**: Unsupervised z-score analysis on rolling temporal windows.
- **Predictive Forecasting**: Linear regression modeling on trailing 30-day data to project budget trajectories.
- **Multi-Channel Alerting**: Context-rich notifications deployed to Slack and AWS SNS.
- **Persistent Data Store**: Relational tracking of costs, anomalies, and alert dispatch logs via PostgreSQL.
- **Interactive Visualization**: Streamlit-based dashboard for exploratory cost analysis.

## Deployment Instructions

### Local Development (Docker)
1. **Clone the Repository**
   ```bash
   git clone https://github.com/azibat92/FinOps-Sentinel-.git
   cd FinOps-Sentinel-
   ```
2. **Configuration**
   ```bash
   cp .env.example .env
   # Update environment variables accordingly
   ```
3. **Container Orchestration**
   ```bash
   docker-compose up -d
   ```
   *Dashboard accessible via `http://localhost:8501`*

### AWS Serverless Deployment
1. **Database Initialization**
   ```bash
   python database/models.py --init
   python ingestion/cost_explorer_client.py --backfill-days 30
   ```
2. **CI/CD Pipeline**
   Deployment is fully automated via GitHub Actions. Push changes to the `main` branch to trigger the Lambda deployment workflow.

## Architectural Design Decisions
- **Relational Storage (PostgreSQL)**: The strongly typed, relational nature of cost and audit data makes PostgreSQL superior to NoSQL alternatives for this workload, particularly for complex temporal aggregations.
- **Statistical Modeling vs. Machine Learning**: At the scale of individual AWS accounts, z-score analysis avoids the overfitting and retraining overhead associated with ML models while maintaining high interpretability for finance teams.
- **Serverless Ingestion (AWS Lambda)**: Cost data updates synchronously once per day; utilizing serverless execution for the ingestion pipeline significantly reduces idle compute costs compared to containerized chron jobs.
- **Python-Native Visualization (Streamlit)**: Facilitates rapid deployment of interactive dashboards without the overhead of provisioning specialized BI infrastructure.

## Production Roadmap
- Integration with AWS Organizations for consolidated billing analysis.
- Implementation of SARIMA or Prophet models for seasonality-aware forecasting.
- Enhanced cost allocation tracking via standardized tagging taxonomies.
- Infrastructure provisioning via Terraform.
- SOC 2 compliant audit logging mechanisms.

---
*Developed by Abdulazeez Daud*
