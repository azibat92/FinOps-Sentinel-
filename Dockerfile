FROM python:3.11-slim

WORKDIR /app

# Install system dependencies (needed for psycopg2 compilation)
RUN apt-get update && apt-get install -y \
    gcc \
    python3-dev \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Initialize DB on startup and run streamlit
CMD python database/models.py --init && \
    python ingestion/cost_explorer_client.py --backfill-days 90 && \
    streamlit run dashboard/app.py --server.port 8501 --server.address 0.0.0.0
