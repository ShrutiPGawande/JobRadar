# Pydantic v2 schemas for profile read/update (Source: API-CONTRACTS.md GET/PUT /profile, DATA-MODEL.md — user_profiles)
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserProfileReadSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    skills: list[str] | None
    target_roles: list[str] | None
    salary_min: int | None
    salary_max: int | None
    location: str | None
    remote_ok: bool
    experience_years: int | None
    bio: str | None
    is_complete: bool
    updated_at: datetime


class ProfileFieldsSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    skills: list[str] | None = None
    target_roles: list[str] | None = None
    salary_min: int | None = None
    salary_max: int | None = None
    location: str | None = None
    remote_ok: bool | None = None
    experience_years: int | None = None
    bio: str | None = None


class ProfileUpdateSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str | None = None
    alert_threshold: int | None = Field(default=None, ge=50, le=100)
    email_alerts: bool | None = None
    profile: ProfileFieldsSchema | None = None


class FullProfileResponseSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: EmailStr
    name: str
    avatar_url: str | None
    alert_threshold: int
    email_alerts: bool
    is_active: bool
    created_at: datetime
    profile: UserProfileReadSchema | None
