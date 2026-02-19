from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class Category(str, Enum):
    BUG = "bug"
    FEATURE_REQUEST = "feature_request"
    SECURITY = "security"
    INFRASTRUCTURE = "infrastructure"
    SUPPORT = "support"


class Severity(str, Enum):
    CRITICAL = "CRITICAL"
    ERROR = "ERROR"
    WARNING = "WARNING"
    INFO = "INFO"
    FEATURE_REQUEST = "FEATURE_REQUEST"


class TicketInput(BaseModel):
    text: str = Field(
        ...,
        min_length=10,
        max_length=50_000,
        description="Raw ticket text from email or CRM",
    )
    source: Optional[str] = Field(
        None, description="Origin system, e.g. 'email', 'zendesk'"
    )
    metadata: Optional[dict] = Field(
        None, description="Arbitrary pass-through metadata"
    )


class TicketAnalysis(BaseModel):
    category: Category
    severity: Severity
    summary: str = Field(..., description="One-paragraph summary of the ticket")
    key_fields: dict = Field(
        default_factory=dict,
        description="Extracted key information (affected_system, steps_to_reproduce, etc.)",
    )


class ResponseDraft(BaseModel):
    subject: str
    body: str
    tone: str = Field(
        ...,
        description="Tone descriptor, e.g. 'urgent-empathetic', 'professional-forward-looking'",
    )


class WebhookResult(BaseModel):
    team: str
    webhook_url: str
    status_code: int
    success: bool
    error: Optional[str] = None


class TicketResponse(BaseModel):
    ticket_id: str
    received_at: datetime
    analysis: TicketAnalysis
    response_draft: ResponseDraft
    routing: list[WebhookResult]
