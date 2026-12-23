# Pydantic v2 schemas — SavedJobRead (+ nested job), StatusUpdate (Source: API-CONTRACTS.md GET/PUT /saved).
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.schemas.job import JobReadSchema


class SavedJobReadSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    job_id: UUID
    status: str
    notes: str | None
    saved_at: datetime
    updated_at: datetime
    job: JobReadSchema


class StatusUpdateSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    status: Literal["saved", "applied", "interview", "offer", "rejected"]
    notes: str | None = None
