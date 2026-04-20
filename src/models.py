from pydantic import BaseModel, Field, field_validator
from datetime import datetime
from typing import Optional


class LeadEvent(BaseModel):
    lead_id: str
    event_code: str
    event_timestamp: datetime
    pipeline_id: Optional[int] = None
    manager_id: Optional[str] = None  # Из lead_assignments
    qualification: Optional[str] = None
    delivery_service: Optional[str] = None
    lifecycle_incomplete: bool = False
    outcome_unknown: bool = False

    class Config:
        populate_by_name = True