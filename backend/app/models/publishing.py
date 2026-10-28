from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.core.db import Base, Timestamps, UUIDPk, utcnow

JOB_STATUSES = (
    "queued",
    "scheduled",
    "publishing",
    "published",
    "failed",
    "outcome_unknown",
    "cancelled",
    "blocked",
    "manual_pending",
)


class SecretRecord(UUIDPk, Base):
    """Authenticated-encrypted secret blobs (OAuth tokens). Never returned by the API.

    In production this table can be swapped for a managed secret store; app records keep
    only ``token_reference`` (this row's id).
    """

    __tablename__ = "secret_records"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    purpose: Mapped[str] = mapped_column(String(60))
    ciphertext: Mapped[str] = mapped_column(Text)
    key_version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    rotated_at: Mapped[datetime | None] = mapped_column(default=None)


class ConnectedAccount(UUIDPk, Timestamps, Base):
    __tablename__ = "connected_accounts"
    __table_args__ = (
        UniqueConstraint("user_id", "platform", "external_account_id"),
        CheckConstraint("platform IN ('linkedin','facebook','x')", name="platform"),
        CheckConstraint(
            "authorization_status IN ('connected','expired','revoked','insufficient_permissions','error')",
            name="auth_status",
        ),
        CheckConstraint("status IN ('enabled','paused','disabled')", name="status"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    platform: Mapped[str] = mapped_column(String(20))
    account_type: Mapped[str] = mapped_column(String(20))  # member | page | user
    external_account_id: Mapped[str] = mapped_column(String(255))
    display_name: Mapped[str] = mapped_column(String(255), default="")
    authorization_status: Mapped[str] = mapped_column(String(30), default="connected")
    granted_permissions: Mapped[list[Any]] = mapped_column(default=list)
    token_reference: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("secret_records.id", ondelete="SET NULL"), default=None
    )
    token_expires_at: Mapped[datetime | None] = mapped_column(default=None)
    status: Mapped[str] = mapped_column(String(20), default="enabled")
    is_sandbox: Mapped[bool] = mapped_column(default=False)
    last_verified_at: Mapped[datetime | None] = mapped_column(default=None)
    last_error: Mapped[str | None] = mapped_column(Text, default=None)


class OAuthState(UUIDPk, Base):
    __tablename__ = "oauth_states"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    platform: Mapped[str] = mapped_column(String(20))
    state_hash: Mapped[str] = mapped_column(String(128), unique=True)
    code_verifier_enc: Mapped[str | None] = mapped_column(Text, default=None)
    expires_at: Mapped[datetime]
    used_at: Mapped[datetime | None] = mapped_column(default=None)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class PublishingJob(UUIDPk, Timestamps, Base):
    __tablename__ = "publishing_jobs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued','scheduled','publishing','published','failed','outcome_unknown','cancelled',"
            "'blocked','manual_pending')",
            name="status",
        ),
        CheckConstraint("trigger IN ('manual','auto')", name="trigger"),
        CheckConstraint("attempt_count >= 0", name="attempts_nonneg"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    draft_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("drafts.id", ondelete="CASCADE"), index=True)
    connected_account_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("connected_accounts.id", ondelete="SET NULL"), default=None
    )
    approval_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("approvals.id", ondelete="SET NULL"), default=None
    )
    platform: Mapped[str] = mapped_column(String(20))
    trigger: Mapped[str] = mapped_column(String(10), default="manual")
    scheduled_at: Mapped[datetime | None] = mapped_column(default=None, index=True)
    status: Mapped[str] = mapped_column(String(20), default="queued", index=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True)
    content_hash: Mapped[str] = mapped_column(String(64))
    revision_number: Mapped[int] = mapped_column(Integer, default=1)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0)
    next_attempt_at: Mapped[datetime | None] = mapped_column(default=None)
    lease_expires_at: Mapped[datetime | None] = mapped_column(default=None)
    external_post_id: Mapped[str | None] = mapped_column(String(255), default=None)
    external_url: Mapped[str | None] = mapped_column(String(2048), default=None)
    last_error_code: Mapped[str | None] = mapped_column(String(60), default=None)
    last_error_category: Mapped[str | None] = mapped_column(String(40), default=None)
    last_error_message: Mapped[str | None] = mapped_column(Text, default=None)
    diagnostics: Mapped[dict[str, Any]] = mapped_column(default=dict)
    published_at: Mapped[datetime | None] = mapped_column(default=None)


class PublishingAttempt(UUIDPk, Base):
    __tablename__ = "publishing_attempts"

    job_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("publishing_jobs.id", ondelete="CASCADE"), index=True)
    attempt_number: Mapped[int] = mapped_column(Integer)
    started_at: Mapped[datetime] = mapped_column(default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(default=None)
    outcome: Mapped[str] = mapped_column(String(30), default="started")
    error_code: Mapped[str | None] = mapped_column(String(60), default=None)
    diagnostics: Mapped[dict[str, Any]] = mapped_column(default=dict)


class PostMetric(UUIDPk, Base):
    __tablename__ = "post_metrics"

    publishing_job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("publishing_jobs.id", ondelete="CASCADE"), index=True
    )
    captured_at: Mapped[datetime] = mapped_column(default=utcnow)
    metric_type: Mapped[str] = mapped_column(String(40))
    metric_value: Mapped[float] = mapped_column(Float)
    source_platform: Mapped[str] = mapped_column(String(20))
