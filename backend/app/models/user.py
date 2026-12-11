from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.core.db import Base, Timestamps, UUIDPk


class User(UUIDPk, Timestamps, Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    display_name: Mapped[str] = mapped_column(String(120))
    professional_description: Mapped[str | None] = mapped_column(Text, default=None)
    preferred_tone: Mapped[str] = mapped_column(String(40), default="thoughtful")
    target_audience: Mapped[str | None] = mapped_column(String(255), default=None)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC")
    reading_level: Mapped[str] = mapped_column(String(20), default="professional")
    default_length: Mapped[str] = mapped_column(String(20), default="medium")
    publishing_preferences: Mapped[dict[str, Any]] = mapped_column(default=dict)
    posting_frequency_per_week: Mapped[int] = mapped_column(Integer, default=3)
    publishing_windows: Mapped[list[Any]] = mapped_column(default=list)  # [{"start":"09:00","end":"17:00"}]
    excluded_days: Mapped[list[Any]] = mapped_column(default=list)  # ["saturday","sunday"]
    integration_settings: Mapped[dict[str, Any]] = mapped_column(default=dict)  # {platform:{enabled,paused}}
    topic_score_weights: Mapped[dict[str, Any] | None] = mapped_column(default=None)
    research_exclusions: Mapped[list[Any]] = mapped_column(default=list)
    excluded_categories: Mapped[list[Any]] = mapped_column(default=list)
    excluded_keywords: Mapped[list[Any]] = mapped_column(default=list)
    learned_preferences: Mapped[dict[str, Any]] = mapped_column(default=dict)
    notification_preferences: Mapped[dict[str, Any]] = mapped_column(default=dict)
    onboarding_state: Mapped[dict[str, Any]] = mapped_column(default=dict)
    theme_preference: Mapped[str] = mapped_column(String(10), default="system")
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # Email verification: a short-lived 6-digit code, stored only as a keyed hash.
    email_verified_at: Mapped[datetime | None] = mapped_column(default=None)
    email_code_hash: Mapped[str | None] = mapped_column(String(128), default=None)
    email_code_expires_at: Mapped[datetime | None] = mapped_column(default=None)
    email_code_sent_at: Mapped[datetime | None] = mapped_column(default=None)
    email_code_attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    @property
    def email_verified(self) -> bool:
        return self.email_verified_at is not None


class AuthSession(UUIDPk, Base):
    __tablename__ = "auth_sessions"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    refresh_token_hash: Mapped[str] = mapped_column(String(128), unique=True)
    client: Mapped[str] = mapped_column(String(20), default="web")
    user_agent: Mapped[str | None] = mapped_column(String(255), default=None)
    created_at: Mapped[datetime]
    expires_at: Mapped[datetime]
    last_used_at: Mapped[datetime | None] = mapped_column(default=None)
    revoked_at: Mapped[datetime | None] = mapped_column(default=None)
