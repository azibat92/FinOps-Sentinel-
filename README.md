# FinOps Sentinel — Cloud Cost Intelligence and Anomaly Detection System

> **Automatically detect cloud spend anomalies, fire real-time alerts, and forecast budget overruns — before the invoice arrives.**

---

## 📌 One-Sentence Summary

FinOps Sentinel pulls daily billing data from the AWS Cost Explorer API, detects spend anomalies using z-score statistical analysis, fires real-time alerts to Slack and email, maintains a PostgreSQL cost history store, and surfaces all findings in an interactive Streamlit dashboard — giving engineering and finance teams a shared view of cloud cost health.

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────┐
│   AWS Cost Explorer API                 │
│   Daily cost by service / region        │
└────────────────────┬────────────────────┘
                     │ boto3
                     ▼
┌─────────────────────────────────────────┐
│   Python Ingestion — AWS Lambda         │
│   • Pull daily cost breakdown           │
│   • Validate + normalise schema         │
│   • Compute day-over-day delta          │
└────────────────────┬────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────┐
│   PostgreSQL — Cost History Store       │
│   daily_cost_by_service                 │
│   cost_anomalies                        │
│   alert_log                             │
│   budget_thresholds                     │
└────────────────────┬────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────┐
│   Anomaly Detection Engine              │
│   • Z-score (rolling 30-day window)     │
│   • Threshold breach detection          │
│   • 3-day moving avg vs 30-day baseline │
│   Severity: LOW / MEDIUM / HIGH         │
└────────────────────┬────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────┐
│   Alert Engine                          │
│   • Slack webhook (rich message blocks) │
│   • Email via AWS SNS                   │
│   • Alert log → PostgreSQL              │
└────────────────────┬────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────┐
│   Streamlit Dashboard                   │
│   • Daily cost by service               │
│   • Anomaly timeline                    │
│   • 30-day spend forecast               │
│   • Budget vs Actual KPI cards          │
│   • Alert history table                 │
└────────────────────┬────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────┐
│   GitHub Actions — CI/CD                │
│   • Scheduled Lambda deploy             │
│   • Unit tests on push                  │
│   • Secrets via GitHub Secrets          │
└─────────────────────────────────────────┘

Scheduling: AWS EventBridge (daily cron)
```

> 📐 Full architecture diagram: [`docs/architecture_diagram.png`](docs/architecture_diagram.png)

---

## 🧩 Problem Statement

Engineering teams routinely discover cloud overspend at the end of the billing cycle, after the cost has already been incurred. There is no systematic, automated mechanism to detect when a service spend begins deviating from its baseline pattern — no alert when an EC2 instance runs at full capacity for 72 hours unnoticed, no flag when S3 storage crosses a threshold, no forecast to tell a team their current burn rate will exceed budget in 12 days.

FinOps Sentinel closes this gap. It monitors cost patterns continuously, detects anomalies in real time, and presents findings through a dashboard that a finance officer and an engineer can both read.

---

## 📊 How Anomaly Detection Works

FinOps Sentinel uses a **z-score approach** on a rolling 30-day window per AWS service:

```
z = (today_cost - rolling_30d_mean) / rolling_30d_std_dev
```

A day is flagged as an anomaly when `|z| > 2.5` — meaning today's cost is more than 2.5 standard deviations from the recent baseline. This catches genuine spikes without over-firing on normal day-to-day variation.

**Why z-score over an ML model at this scale?**
- Interpretable: a finance officer can understand "EC2 spend was 3.2 standard deviations above its 30-day average"
- No training data required — works from day 31 onwards
- Computationally trivial — runs in milliseconds per service
- A rolling window automatically adapts the baseline as spend patterns shift

**Severity tiers:**

| Z-score range | Severity | Action |
|--------------|----------|--------|
| 2.5 – 3.5 | LOW | Slack notification only |
| 3.5 – 5.0 | MEDIUM | Slack + email via SNS |
| > 5.0 | HIGH | Slack + email + PagerDuty (production) |

---

## 🔑 Key Features

| Feature | Description |
|---------|-------------|
| **Daily ingestion** | Pulls cost breakdown from Cost Explorer by service, region, and linked account |
| **Anomaly detection** | Z-score analysis per service on rolling 30-day window |
| **Spend forecasting** | Linear regression on trailing 30 days projected 30 days forward |
| **Budget alerts** | Configurable per-service thresholds trigger trajectory alerts |
| **Rich Slack alerts** | Service name, today's cost, 30d average, z-score, severity, dashboard link |
| **PostgreSQL history** | Full cost + anomaly + alert audit trail |
| **Streamlit dashboard** | Interactive cost explorer accessible to both engineers and finance |
| **Mock data mode** | Full demo without a real AWS account — runs locally via Docker |

---

## ⚙️ Setup Instructions

### Option A — Local (Docker)

```bash
git clone https://github.com/abdulazeezdaud/finops-sentinel.git
cd finops-sentinel

# Copy and fill in your config
cp .env.example .env

# Start PostgreSQL + Streamlit dashboard
docker-compose up
```

Access the dashboard at `http://localhost:8501`

### Option B — AWS Deployment

#### Prerequisites
- AWS account with Cost Explorer enabled
- Python ≥ 3.11 + AWS CLI configured
- PostgreSQL instance (self-hosted or Amazon RDS)

#### Steps

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Configure environment
cp .env.example .env
# Edit .env: DATABASE_URL, SLACK_WEBHOOK_URL, SNS_TOPIC_ARN, AWS credentials

# 3. Initialise the database
python database/models.py --init

# 4. Run ingestion manually (first load)
python ingestion/cost_explorer_client.py --backfill-days 30

# 5. Deploy Lambda + EventBridge via GitHub Actions
# Push to main → workflow auto-deploys
```

### Environment Variables

| Variable | Description |
|----------|-------------|
| `DATABASE_URL` | PostgreSQL connection string |
| `SLACK_WEBHOOK_URL` | Incoming webhook URL from Slack App |
| `SNS_TOPIC_ARN` | ARN of SNS topic for email alerts |
| `Z_SCORE_THRESHOLD` | Anomaly sensitivity (default: `2.5`) |
| `MOCK_MODE` | Set to `true` to use mock data (no AWS needed) |
| `AWS_DEFAULT_REGION` | AWS region for Cost Explorer API calls |

---

## 🖥️ Dashboard Screenshot

> _Screenshot will be added after first deployment. See `docs/dashboard_screenshot.png`._

---

## 📱 Example Slack Alert

```
🚨 [HIGH] Cost Anomaly Detected — Amazon EC2

Service:       Amazon EC2
Date:          2024-03-15
Today's Cost:  $847.23
30d Average:   $312.45
Deviation:     +171%
Z-Score:       5.8
Severity:      HIGH

👉 View Dashboard: https://your-dashboard-url
```

> _Full mock alert screenshot: `docs/slack_alert_example.png`_

---

## 🧠 Design Decisions

| Decision | Rationale |
|----------|-----------|
| **PostgreSQL over DynamoDB** | Cost data has a strongly relational structure (service × date × account). SQL aggregations (rolling windows, GROUP BY service) are native to PostgreSQL and would require expensive scan patterns in DynamoDB. RDS PostgreSQL also provides ACID guarantees on the alert log — critical for an audit trail. |
| **Z-score over ML model** | At the scale of a single AWS account (10–20 services), an ML model would overfit to sparse data and require retraining infrastructure. Z-score is statistically sound, requires no training phase, and produces interpretable outputs that finance stakeholders can validate. |
| **Streamlit over Power BI / Grafana** | Streamlit is Python-native, version-controlled alongside the pipeline code, and deployable as a container — no separate BI infrastructure needed. For an audience that includes engineers, a code-first dashboard is preferable to a proprietary BI tool. |
| **Lambda over always-on service** | Cost data updates once daily. A persistent process running 24/7 to perform a 30-second daily job is wasteful. Lambda billed per 100ms execution is the correct architectural choice. |
| **GitHub Actions for CI/CD** | Secrets management via GitHub Secrets is secure and integrated. The workflow deploys directly to Lambda without additional CD tooling overhead. |

---

## ⚠️ Limitations & Production Roadmap

**Current limitations:**
- Single AWS account (no AWS Organizations consolidation)
- Linear regression forecasting — no seasonality modelling
- PostgreSQL must be reachable from Lambda (requires VPC config in prod)
- Slack webhook is unauthenticated (rotate regularly)

**What a production version would add:**
- Multi-account Cost Explorer consolidation via AWS Organizations
- Prophet or SARIMA for seasonal spend forecasting
- Cost allocation tag breakdown (by team, product, environment)
- ML-based detection (Isolation Forest) for multi-dimensional anomalies
- PagerDuty integration for HIGH severity alerts
- Terraform IaC for RDS + Lambda + VPC provisioning
- SOC 2 aligned audit logging

---

## 🎯 Target Roles

Cloud Engineer · FinOps Engineer · Cloud Cost Analyst · DevOps Engineer · Data Engineer

---

## 📁 Repository Structure

```
finops-sentinel/
├── ingestion/          # Cost Explorer API client + mock data
├── detection/          # Anomaly detector + forecaster
├── alerts/             # Slack + SNS notifiers
├── database/           # PostgreSQL models, migrations, queries
├── dashboard/          # Streamlit app
├── tests/              # Unit tests
├── docs/               # Architecture + design decisions
├── .github/workflows/  # CI/CD pipeline
├── lambda_handler.py   # AWS Lambda entry point
├── docker-compose.yml  # Local dev environment
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

---

## 🤝 Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

---

*Built by [Abdulazeez Daud](https://github.com/abdulazeezdaud) — Cloud & Data Engineer | FinOps Domain*
