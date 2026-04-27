"""
test_ingestion.py
-----------------
Unit tests for data ingestion schema validation.
"""

from datetime import date
import pytest
from pydantic import ValidationError

from ingestion.schema import CostRecord, validate_cost_records

class TestSchemaValidation:
    def test_valid_record(self):
        record = CostRecord(
            date=date(2024, 3, 1),
            service="Amazon S3",
            region="us-east-1",
            unblended_cost=10.5,
            usage_quantity=100.0
        )
        assert record.service == "Amazon S3"
        assert record.region == "us-east-1"
        assert record.currency == "USD"

    def test_negative_cost_fails(self):
        with pytest.raises(ValidationError):
            CostRecord(
                date=date(2024, 3, 1),
                service="Amazon S3",
                region="us-east-1",
                unblended_cost=-5.0,
                usage_quantity=100.0
            )

    def test_region_normalisation(self):
        record = CostRecord(
            date=date(2024, 3, 1),
            service="AWS Support (Business)",
            region="",  # Empty region from global services
            unblended_cost=100.0,
            usage_quantity=1.0
        )
        assert record.region == "global"

    def test_validate_cost_records_skips_invalid(self):
        raw_data = [
            # Valid
            {"date": "2024-03-01", "service": "EC2", "region": "us-east-1", "unblended_cost": 10.0, "usage_quantity": 1},
            # Invalid (missing service)
            {"date": "2024-03-01", "region": "us-east-1", "unblended_cost": 10.0, "usage_quantity": 1},
            # Invalid (negative cost)
            {"date": "2024-03-01", "service": "EC2", "region": "us-east-1", "unblended_cost": -10.0, "usage_quantity": 1},
        ]
        
        validated = validate_cost_records(raw_data)
        assert len(validated) == 1
        assert validated[0].service == "EC2"
