# Pydantic schemas — JobCreateSchema (internal normalizer payload), JobMatchRead, JobRead (Source: DATA-MODEL.md, API-CONTRACTS.md).
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class JobCreateSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    title: str
    company: str
    location: str | None
    description: str
    url: str
    source: str
    is_remote: bool = False
    min_experience_years: int | None = None
    salary_range: str | None = None
    tags: list[str] = []
    posted_at: datetime | None = None


class JobMatchReadSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    score: int
    reasons: list[str] | None
    highlights: list[str] | None
    concerns: list[str] | None


class JobReadSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    company: str
    location: str | None
    url: str
    source: str
    is_remote: bool
    min_experience_years: int | None = None
    salary_range: str | None
    tags: list[str] | None = None
    posted_at: datetime | None
    scraped_at: datetime
    description: str | None = None  # populated only on the detail endpoint
    is_saved: bool = False
