# Pydantic v2 schemas for users and auth tokens (Source: API-CONTRACTS.md §4, DATA-MODEL.md — users table)
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserRegisterSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    email: EmailStr
    name: str
    password: str = Field(min_length=8)


class UserLoginSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    email: EmailStr
    password: str


class UserReadSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: EmailStr
    name: str
    avatar_url: str | None
    alert_threshold: int
    email_alerts: bool
    is_active: bool
    created_at: datetime


class TokenSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class AuthResponseSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserReadSchema


class RefreshRequestSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    refresh_token: str


class RefreshResponseSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    access_token: str
    token_type: str = "bearer"
