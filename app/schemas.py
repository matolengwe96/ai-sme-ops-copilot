from __future__ import annotations

from datetime import datetime
from typing import Literal
import uuid

from pydantic import BaseModel, ConfigDict, Field

ServiceType = Literal[
    "commercial_termite_inspection",
    "residential_pest_treatment",
    "hvac_seasonal_tuneup",
    "emergency_rodent_exclusion",
]


class LeadEventIn(BaseModel):
    event_id: str = Field(..., min_length=1, max_length=128)
    service_type: ServiceType
    property_sqft: int = Field(..., gt=0)
    customer_name: str = Field(..., min_length=1, max_length=255)
    customer_email: str = Field(..., min_length=3, max_length=255)
    proposed_quote_override_usd: float | None = Field(default=None, ge=0)
    notes: str | None = None


class CallEventIn(BaseModel):
    event_id: str = Field(..., min_length=1, max_length=128)
    source: str | None = None
    caller_phone: str | None = None
    customer_name: str = Field(..., min_length=1, max_length=255)
    customer_email: str | None = None
    duration_seconds: int = Field(..., ge=0)
    transcript: str = Field(..., min_length=1)
    summary: str | None = None
    urgency: str = Field(default="normal", min_length=1, max_length=32)


class EventIngestOut(BaseModel):
    status: Literal["accepted", "duplicate_ignored"]
    event_id: str
    triage_item_id: uuid.UUID
    qa_status: str
    flag_reasons: list[str] = Field(default_factory=list)


class TriageItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    item_type: str
    customer_name: str
    customer_email: str | None = None
    caller_phone: str | None = None
    urgency: str
    service_type: str | None = None
    property_sqft: int | None = None
    quoted_price_usd: float | None = None
    floor_price_usd: float | None = None
    discount_pct: float = 0.0
    confidence_score: float = 0.9
    draft_subject: str | None = None
    draft_body: str | None = None
    qa_status: str
    flag_reasons: list[str] = Field(default_factory=list)
    created_at: datetime


class OperatorDecisionIn(BaseModel):
    reviewer: str = Field(..., min_length=1, max_length=128)
    decision: Literal["approve", "edit_and_approve", "reject"]
    corrected_price_usd: float | None = Field(default=None, ge=0)
    corrected_draft_body: str | None = None
    notes: str | None = None