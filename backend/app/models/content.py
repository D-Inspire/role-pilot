from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.core.db import Base, Timestamps, UUIDPk, utcnow

# FR-056 — the nine publishing states.
DRAFT_STATES = (
    "draft",
    "needs_review",
    "approved",
    "scheduled",
    "publishing",
    "published",
    "failed",
    "rejected",
    "cancelled",
)
PLATFORMS = ("linkedin", "facebook", "x")
RISK_LEVELS = ("low", "medium", "high")


class Draft(UUIDPk, Timestamps, Base):
    __tablename__ = "drafts"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft','needs_review','approved','scheduled','publishing','published','failed',"
            "'rejected','cancelled')",
            name="status",
        ),
        CheckConstraint("platform IN ('linkedin','facebook','x')", name="platform"),
        CheckConstraint("risk_level IN ('low','medium','high')", name="risk_level"),
        CheckConstraint("revision_number >= 1", name="revision_positive"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    topic_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("research_topics.id", ondelete="SET NULL"), index=True, default=None
    )
    variant_group: Mapped[uuid.UUID] = mapped_column(Uuid, default=uuid.uuid4, index=True)
    platform: Mapped[str] = mapped_column(String(20))
    category: Mapped[str] = mapped_column(String(40), default="analysis")
    angle: Mapped[str] = mapped_column(Text, default="")
    hook: Mapped[str] = mapped_column(Text, default="")
    content: Mapped[str] = mapped_column(Text)
    thread_parts: Mapped[list[Any]] = mapped_column(default=list)
    hashtags: Mapped[list[Any]] = mapped_column(default=list)
    revision_number: Mapped[int] = mapped_column(Integer, default=1)
    content_hash: Mapped[str] = mapped_column(String(64))
    risk_level: Mapped[str] = mapped_column(String(10), default="medium")
    risk_flags: Mapped[list[Any]] = mapped_column(default=list)
    verification_status: Mapped[str] = mapped_column(String(20), default="pending")
    verification_results: Mapped[list[Any]] = mapped_column(default=list)
    approval_requirement: Mapped[str] = mapped_column(String(30), default="manual_required")
    status: Mapped[str] = mapped_column(String(20), default="draft", index=True)
    source_references: Mapped[list[Any]] = mapped_column(default=list)
    personal_references: Mapped[list[Any]] = mapped_column(default=list)
    generation_model: Mapped[str] = mapped_column(String(80), default="local-template")
    prompt_version: Mapped[str] = mapped_column(String(40), default="")
    tone: Mapped[str] = mapped_column(String(40), default="thoughtful")
    length: Mapped[str] = mapped_column(String(20), default="medium")
    reading_level: Mapped[str] = mapped_column(String(20), default="professional")
    audience: Mapped[str] = mapped_column(String(255), default="")
    scheduled_at: Mapped[datetime | None] = mapped_column(default=None)
    last_validated_hash: Mapped[str | None] = mapped_column(String(64), default=None)
    last_validated_at: Mapped[datetime | None] = mapped_column(default=None)
    feedback: Mapped[list[Any]] = mapped_column(default=list)
    manually_published: Mapped[bool] = mapped_column(Boolean, default=False)
    # Real, openly licensed photo for the post (app/media/images.py), or {"status": "none", "reason": ...}.
    image: Mapped[dict[str, Any] | None] = mapped_column(default=None, nullable=True)


class DraftRevision(UUIDPk, Base):
    __tablename__ = "draft_revisions"
    __table_args__ = (UniqueConstraint("draft_id", "revision_number"),)

    draft_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("drafts.id", ondelete="CASCADE"), index=True)
    revision_number: Mapped[int] = mapped_column(Integer)
    hook: Mapped[str] = mapped_column(Text, default="")
    content: Mapped[str] = mapped_column(Text)
    thread_parts: Mapped[list[Any]] = mapped_column(default=list)
    content_hash: Mapped[str] = mapped_column(String(64))
    change_source: Mapped[str] = mapped_column(String(30))
    change_note: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class Approval(UUIDPk, Base):
    __tablename__ = "approvals"
    __table_args__ = (
        CheckConstraint("decision IN ('approved','rejected','auto_approved')", name="decision"),
    )

    draft_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("drafts.id", ondelete="CASCADE"), index=True)
    reviewer_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), default=None
    )
    decision: Mapped[str] = mapped_column(String(20))
    reason: Mapped[str | None] = mapped_column(Text, default=None)
    approved_revision: Mapped[int] = mapped_column(Integer)
    approved_content_hash: Mapped[str] = mapped_column(String(64))
    platform: Mapped[str] = mapped_column(String(20))
    connected_account_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("connected_accounts.id", ondelete="SET NULL"), default=None
    )
    policy_version: Mapped[int] = mapped_column(Integer, default=1)
    invalidated_at: Mapped[datetime | None] = mapped_column(default=None)
    invalidation_reason: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class PublishingPolicy(UUIDPk, Timestamps, Base):
    """Per-user policy. Automatic publishing is disabled by default (FR-058)."""

    __tablename__ = "publishing_policies"
    __table_args__ = (
        CheckConstraint("mode IN ('manual','conditional','hybrid')", name="mode"),
        CheckConstraint("max_auto_risk IN ('low','medium')", name="max_auto_risk"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True
    )
    mode: Mapped[str] = mapped_column(String(20), default="manual")
    auto_publish_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    publishing_paused: Mapped[bool] = mapped_column(Boolean, default=False)
    paused_platforms: Mapped[list[Any]] = mapped_column(default=list)
    auto_platforms: Mapped[list[Any]] = mapped_column(default=list)
    auto_categories: Mapped[list[Any]] = mapped_column(default=list)
    routine_categories: Mapped[list[Any]] = mapped_column(default=lambda: ["tutorial", "explainer"])
    auto_pillars: Mapped[list[Any]] = mapped_column(default=list)
    auto_windows: Mapped[list[Any]] = mapped_column(default=list)
    max_auto_risk: Mapped[str] = mapped_column(String(10), default="low")
    policy_version: Mapped[int] = mapped_column(Integer, default=1)
