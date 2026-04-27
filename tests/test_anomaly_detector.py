"""
test_anomaly_detector.py
------------------------
Unit tests for the Z-score anomaly detection engine.
"""

import pandas as pd
import pytest
import numpy as np

from detection.anomaly_detector import compute_z_scores, detect_anomalies, _classify_severity

class TestAnomalyDetector:
    def setup_method(self):
        # Create a baseline of 30 days of ~100 cost
        dates = pd.date_range("2024-01-01", periods=32)
        costs = np.random.normal(100, 2, 30).tolist()
        
        # Add a normal day
        costs.append(102)
        
        # Add a huge spike day (anomaly)
        costs.append(350)
        
        self.df = pd.DataFrame({
            "date": dates,
            "service": ["Amazon EC2"] * 32,
            "region": ["us-east-1"] * 32,
            "unblended_cost": costs
        })

    def test_classify_severity(self):
        assert _classify_severity(2.0) is None
        assert _classify_severity(2.6) == "LOW"
        assert _classify_severity(4.0) == "MEDIUM"
        assert _classify_severity(6.0) == "HIGH"

    def test_compute_z_scores(self):
        result = compute_z_scores(self.df)
        
        # Check columns added
        assert "rolling_mean" in result.columns
        assert "z_score" in result.columns
        assert "is_anomaly" in result.columns
        
        # Check the spike was caught
        last_row = result.iloc[-1]
        assert last_row["is_anomaly"] is True
        assert last_row["anomaly_severity"] == "HIGH"
        assert last_row["z_score"] > 5.0

        # Check the normal day was not caught
        prev_row = result.iloc[-2]
        assert prev_row["is_anomaly"] is False

    def test_detect_anomalies_returns_results(self):
        results = detect_anomalies(self.df)
        assert len(results) == 32
        
        # The last one should be flagged
        flagged = [r for r in results if r.is_anomaly]
        assert len(flagged) == 1
        assert flagged[0].service == "Amazon EC2"
        assert flagged[0].unblended_cost == 350.0
