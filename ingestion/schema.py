"""
schema.py
---------
Pydantic models and validation for cost records ingested from
the AWS Cost Explorer API or mock data generator.
"""

from datetime import date
from typing import Optional

from pydantic import BaseModel, Field, field_validator


class CostRecord(BaseModel):
    """Represents a single daily cost entry for one AWS service + region."""

    date: date
    service: str = Field(min_length=1)
    region: str = Field(min_length=1)
    linked_account_id: str = ""
    unblended_cost: float = Field(ge=0.0)
    usage_quantity: float = Field(ge=0.0)
    currency: str = "USD"

    # Derived fields — computed after DB lookup
    cost_delta_1d: Optional[float] = None
    z_score: Optional[float] = None
    is_anomaly: Optional[bool] = None
    anomaly_severity: Optional[str] = None

    @field_validator("service")
    @classmethod
    def normalise_service_name(cls, v: str) -> str:
        return v.strip()

    @field_validator("region")
    @classmethod
    def normalise_region(cls, v: str) -> str:
        return v.strip().lower() if v else "global"

    @field_validator("anomaly_severity")
    @classmethod
    def validate_severity(cls, v: Optional[str]) -> Optional[str]:
        valid = {None, "LOW", "MEDIUM", "HIGH"}
        if v not in valid:
            raise ValueError(f"anomaly_severity must be one of {valid}")
        return v


def validate_cost_records(raw_records: list[dict]) -> list[CostRecord]:
    """
    Validate a list of raw dicts against the CostRecord schema.
    Logs and skips any records that fail validation.
    """
    import logging
    logger = logging.getLogger(__name__)

    validated = []
    for i, record in enumerate(raw_records):
        try:
            validated.append(CostRecord(**record))
        except Exception as exc:
            logger.warning(f"Record {i} failed validation: {exc} — {record}")
    return validated
