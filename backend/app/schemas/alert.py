# Pydantic v2 schemas — AlertRead (+ nested job), MarkReadRequest (Source: API-CONTRACTS.md GET/POST /alerts).
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class AlertJobSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    company: str
    url: str
    location: str | None


class AlertReadSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    job: AlertJobSchema
    score: int
    sent_via: str
    is_read: bool
    sent_at: datetime


class MarkReadRequestSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    alert_ids: list[UUID] | None = None
    all: bool = False
