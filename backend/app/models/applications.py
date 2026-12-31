from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.core.db import Base, EncryptedJSON, EncryptedText, Timestamps, UUIDPk, utcnow

# JOB-015 state machine.
APPLICATION_STATES = (
    "discovered",
    "shortlisted",
    "preparing",
    "ready_for_review",
    "confirmed_for_submission",
    "submitting",
    "submitted",
    "failed",
    "needs_user_action",
    "outcome_unknown",
    "rejected",
    "archived",
)


class ApplicationPackage(UUIDPk, Timestamps, Base):
    __tablename__ = "application_packages"
    __table_args__ = (
        UniqueConstraint("job_listing_id", "user_id", "revision"),
        CheckConstraint("status IN ('draft','ready_for_review','superseded','withdrawn')", name="status"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    job_listing_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("job_listings.id", ondelete="CASCADE"), index=True
    )
    revision: Mapped[int] = mapped_column(Integer, default=1)
    resume_asset_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, default=None)
    resume_text: Mapped[str] = mapped_column(EncryptedText, default="")  # generated variant, encrypted at rest
    cover_letter_text: Mapped[str] = mapped_column(EncryptedText, default="")
    answers_json: Mapped[list[Any]] = mapped_column(EncryptedJSON, default=list)
    requirement_matrix_json: Mapped[list[Any]] = mapped_column(default=list)
    unresolved_questions: Mapped[list[Any]] = mapped_column(default=list)
    checklist: Mapped[list[Any]] = mapped_column(default=list)
    attachments: Mapped[list[Any]] = mapped_column(default=list)  # [{asset_id, filename, content_hash}]
    risk_flags: Mapped[list[Any]] = mapped_column(default=list)
    claim_validation: Mapped[list[Any]] = mapped_column(default=list)
    package_hash: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20), default="draft")
    generation_notes: Mapped[str | None] = mapped_column(Text, default=None)


class ApplicationAsset(UUIDPk, Base):
    __tablename__ = "application_assets"
    __table_args__ = (
        CheckConstraint("asset_type IN ('resume','cover_letter','portfolio','other')", name="asset_type"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    package_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("application_packages.id", ondelete="SET NULL"), default=None
    )
    asset_type: Mapped[str] = mapped_column(String(20))
    filename: Mapped[str] = mapped_column(String(255))
    mime_type: Mapped[str] = mapped_column(String(120))
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    storage_reference: Mapped[str] = mapped_column(String(512))  # encrypted blob key
    text_storage_reference: Mapped[str | None] = mapped_column(String(512), default=None)
    content_hash: Mapped[str] = mapped_column(String(64))
    source_evidence_json: Mapped[dict[str, Any]] = mapped_column(default=dict)
    generated_or_uploaded: Mapped[str] = mapped_column(String(20), default="uploaded")
    is_default_resume: Mapped[bool] = mapped_column(Boolean, default=False)
    deleted_at: Mapped[datetime | None] = mapped_column(default=None)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class Application(UUIDPk, Timestamps, Base):
    __tablename__ = "applications"
    __table_args__ = (
        UniqueConstraint("user_id", "job_listing_id"),
        CheckConstraint(
            "state IN ('discovered','shortlisted','preparing','ready_for_review','confirmed_for_submission',"
            "'submitting','submitted','failed','needs_user_action','outcome_unknown','rejected','archived')",
            name="state",
        ),
        CheckConstraint("submission_mode IN ('manual_handoff','connector','email')", name="mode"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    job_listing_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("job_listings.id", ondelete="CASCADE"), index=True
    )
    package_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("application_packages.id", ondelete="SET NULL"), default=None
    )
    state: Mapped[str] = mapped_column(String(30), default="discovered", index=True)
    origin: Mapped[str] = mapped_column(String(20), default="discovered", server_default="discovered")  # | pasted_link
    # The address the user chose to email this application to (MAIL-003): source_field | extracted | user
    recipient_email: Mapped[str | None] = mapped_column(String(320), default=None)
    recipient_source: Mapped[str | None] = mapped_column(String(20), default=None)
    email_subject: Mapped[str | None] = mapped_column(String(255), default=None)  # None = the default subject
    destination_url: Mapped[str | None] = mapped_column(String(2048), default=None)
    destination_domain: Mapped[str | None] = mapped_column(String(255), default=None)
    submission_mode: Mapped[str] = mapped_column(String(20), default="manual_handoff")
    confirmation_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, default=None)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), unique=True, default=None)
    external_application_id: Mapped[str | None] = mapped_column(String(255), default=None)
    submitted_at: Mapped[datetime | None] = mapped_column(default=None)
    outcome_status: Mapped[str] = mapped_column(String(30), default="none")
    last_error_code: Mapped[str | None] = mapped_column(String(60), default=None)
    last_error_message: Mapped[str | None] = mapped_column(Text, default=None)
    required_user_action: Mapped[str | None] = mapped_column(Text, default=None)
    notes: Mapped[str | None] = mapped_column(Text, default=None)
    follow_up_at: Mapped[datetime | None] = mapped_column(default=None)


class ApplicationConfirmation(UUIDPk, Base):
    __tablename__ = "application_confirmations"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    application_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("applications.id", ondelete="CASCADE"), index=True
    )
    job_listing_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    package_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    package_revision: Mapped[int] = mapped_column(Integer)
    package_hash: Mapped[str] = mapped_column(String(64))
    attachments_hash: Mapped[str] = mapped_column(String(64))
    destination_domain: Mapped[str] = mapped_column(String(255))
    confirmed_action: Mapped[str] = mapped_column(String(40), default="submit_application")
    challenge_hash: Mapped[str] = mapped_column(String(128))
    requested_at: Mapped[datetime] = mapped_column(default=utcnow)
    confirmed_at: Mapped[datetime | None] = mapped_column(default=None)
    expires_at: Mapped[datetime]
    invalidated_at: Mapped[datetime | None] = mapped_column(default=None)
    invalidation_reason: Mapped[str | None] = mapped_column(Text, default=None)
    used: Mapped[bool] = mapped_column(Boolean, default=False)
    # Email mode (MAIL-009): hash of sender account, recipient, subject, body and attachment as presented.
    email_binding_hash: Mapped[str | None] = mapped_column(String(64), default=None)
    mail_account_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, default=None)
    # CV designer (CVD-008): the CV style frozen when this confirmation was requested.
    cv_style_snapshot: Mapped[dict[str, Any] | None] = mapped_column(default=None)


class ApplicationEvent(UUIDPk, Base):
    __tablename__ = "application_events"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    application_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("applications.id", ondelete="CASCADE"), index=True
    )
    event_type: Mapped[str] = mapped_column(String(60))
    actor_type: Mapped[str] = mapped_column(String(20), default="user")
    event_metadata_redacted: Mapped[dict[str, Any]] = mapped_column(default=dict)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class JobReminder(UUIDPk, Base):
    __tablename__ = "job_reminders"
    __table_args__ = (UniqueConstraint("application_id", "reminder_type", "scheduled_at"),)

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    application_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("applications.id", ondelete="CASCADE"), index=True
    )
    reminder_type: Mapped[str] = mapped_column(String(30))  # deadline | follow_up | custom
    scheduled_at: Mapped[datetime]
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending|delivered|cancelled
    message: Mapped[str] = mapped_column(Text, default="")
    delivered_at: Mapped[datetime | None] = mapped_column(default=None)


class CvStyleSettings(Base):
    """A user's default CV design (PRD v1.2 CVD-007): template, colours, font, section order/visibility."""

    __tablename__ = "cv_style_settings"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    style: Mapped[dict[str, Any]] = mapped_column(default=dict)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)
