from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ErrorBody(BaseModel):
    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class ErrorResponse(BaseModel):
    error: ErrorBody


class Message(BaseModel):
    message: str


# ---------------------------------------------------------------- auth / settings -------------
class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=256)
    display_name: str = Field(min_length=1, max_length=120)
    timezone: str = "UTC"


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)
    client: str = Field(default="web", pattern="^(web|mobile)$")


class TokenOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"  # noqa: S105 - OAuth token type, not a secret
    expires_in: int


class RefreshIn(BaseModel):
    refresh_token: str | None = None


class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ForgotPasswordOut(BaseModel):
    message: str
    # Development only, when no SMTP server is configured: lets the reset flow be exercised locally.
    dev_reset_token: str | None = None


class ResetPasswordIn(BaseModel):
    token: str = Field(min_length=1, max_length=2048)
    new_password: str = Field(min_length=12, max_length=256)


class ChangePasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=12, max_length=256)


class PublishingWindow(BaseModel):
    start: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    end: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    days: list[str] = Field(default_factory=list)


class UserOut(ORM):
    id: uuid.UUID
    email: str
    display_name: str
    professional_description: str | None
    preferred_tone: str
    target_audience: str | None
    timezone: str
    reading_level: str
    default_length: str
    publishing_preferences: dict[str, Any]
    posting_frequency_per_week: int
    publishing_windows: list[Any]
    excluded_days: list[Any]
    integration_settings: dict[str, Any]
    topic_score_weights: dict[str, Any] | None
    research_exclusions: list[Any]
    excluded_categories: list[Any]
    excluded_keywords: list[Any]
    notification_preferences: dict[str, Any]
    onboarding_state: dict[str, Any]
    theme_preference: str
    is_admin: bool
    email_verified: bool
    created_at: datetime


class RegisterOut(UserOut):
    # Development only, when no SMTP server is configured: lets sign-up be exercised locally.
    dev_verification_code: str | None = None


class VerifyEmailIn(BaseModel):
    email: EmailStr
    code: str = Field(pattern=r"^\d{6}$")
    client: str = Field(default="web", pattern="^(web|mobile)$")


class ResendCodeIn(BaseModel):
    email: EmailStr


class ResendCodeOut(BaseModel):
    message: str
    retry_after_seconds: int = 0
    dev_verification_code: str | None = None


class SettingsIn(BaseModel):
    display_name: str | None = Field(default=None, max_length=120)
    professional_description: str | None = Field(default=None, max_length=2000)
    preferred_tone: str | None = Field(default=None, pattern="^(thoughtful|practical|conversational|authoritative)$")
    target_audience: str | None = Field(default=None, max_length=255)
    timezone: str | None = None
    reading_level: str | None = Field(default=None, pattern="^(general|professional|expert)$")
    default_length: str | None = Field(default=None, pattern="^(short|medium|long)$")
    publishing_preferences: dict[str, Any] | None = None
    posting_frequency_per_week: int | None = Field(default=None, ge=0, le=50)
    publishing_windows: list[PublishingWindow] | None = None
    excluded_days: list[str] | None = None
    integration_settings: dict[str, dict[str, bool]] | None = None
    topic_score_weights: dict[str, float] | None = None
    research_exclusions: list[str] | None = None
    excluded_categories: list[str] | None = None
    excluded_keywords: list[str] | None = None
    notification_preferences: dict[str, Any] | None = None
    theme_preference: str | None = Field(default=None, pattern="^(system|light|dark)$")

    @field_validator("excluded_days")
    @classmethod
    def _days(cls, v: list[str] | None) -> list[str] | None:
        valid = {"monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"}
        if v is not None and not {d.lower() for d in v} <= valid:
            raise ValueError("excluded_days must be weekday names")
        return [d.lower() for d in v] if v is not None else v

    @field_validator("excluded_categories")
    @classmethod
    def _cats(cls, v: list[str] | None) -> list[str] | None:
        valid = {"contact_info", "financial", "government_id", "health", "relationships", "credentials"}
        if v is not None and not set(v) <= valid:
            raise ValueError(f"excluded_categories must be within {sorted(valid)}")
        return v


class DeviceTokenIn(BaseModel):
    platform: str = Field(pattern="^(android|ios)$")
    token: str = Field(min_length=10, max_length=4096)


# ---------------------------------------------------------------- notifications ----------------
class NotificationOut(ORM):
    id: uuid.UUID
    type: str
    title: str
    body: str
    resource_type: str | None
    resource_id: str | None
    item_status: str
    severity: str
    deep_link: str | None
    read_at: datetime | None
    created_at: datetime


class AuditEventOut(ORM):
    id: uuid.UUID
    event_type: str
    resource_type: str
    resource_id: str | None
    actor_type: str
    event_metadata: dict[str, Any]
    created_at: datetime
