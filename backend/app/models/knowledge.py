from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.core.config import get_settings
from app.core.db import Base, EmbeddingType, Timestamps, UUIDPk, utcnow

CLAIM_TYPES = (
    "demonstrated_skill",
    "stated_experience",
    "emerging_interest",
    "unsupported_assumption",
    "opinion_pattern",
    "communication_style",
)
VERIFICATION_STATUSES = ("evidence_backed", "hypothesis", "user_approved", "user_corrected", "rejected")


class KnowledgeChunk(UUIDPk, Base):
    __tablename__ = "knowledge_chunks"
    __table_args__ = (UniqueConstraint("message_id", "chunk_index"),)

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    message_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("conversation_messages.id", ondelete="CASCADE"), index=True
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("conversations.id", ondelete="CASCADE"), index=True
    )
    chunk_index: Mapped[int] = mapped_column(Integer, default=0)
    chunk_text: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float] | None] = mapped_column(EmbeddingType(get_settings().embedding_dim), default=None)
    embedding_model: Mapped[str] = mapped_column(String(80), default="local-hash-v1")
    source_reference: Mapped[dict[str, Any]] = mapped_column(default=dict)
    source_timestamp: Mapped[datetime | None] = mapped_column(default=None)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class ProfileClaim(UUIDPk, Timestamps, Base):
    __tablename__ = "profile_claims"
    __table_args__ = (
        CheckConstraint(
            "claim_type IN ('demonstrated_skill','stated_experience','emerging_interest',"
            "'unsupported_assumption','opinion_pattern','communication_style')",
            name="claim_type",
        ),
        CheckConstraint(
            "verification_status IN ('evidence_backed','hypothesis','user_approved','user_corrected','rejected')",
            name="verification",
        ),
        CheckConstraint("confidence >= 0 AND confidence <= 1", name="confidence_range"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    claim_type: Mapped[str] = mapped_column(String(40))
    subject: Mapped[str] = mapped_column(String(120), index=True)
    category: Mapped[str] = mapped_column(String(80), default="general")
    claim_text: Mapped[str] = mapped_column(Text)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    evidence_references: Mapped[list[Any]] = mapped_column(default=list)
    verification_status: Mapped[str] = mapped_column(String(30), default="hypothesis")
    user_feedback: Mapped[str | None] = mapped_column(Text, default=None)
    profile_version: Mapped[int] = mapped_column(Integer, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class ProfileVersion(UUIDPk, Base):
    __tablename__ = "profile_versions"
    __table_args__ = (UniqueConstraint("user_id", "version"),)

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    version: Mapped[int] = mapped_column(Integer)
    change_type: Mapped[str] = mapped_column(String(30))
    change_summary: Mapped[str] = mapped_column(Text)
    snapshot: Mapped[dict[str, Any]] = mapped_column(default=dict)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class ContentPillar(UUIDPk, Timestamps, Base):
    __tablename__ = "content_pillars"
    __table_args__ = (CheckConstraint("status IN ('proposed','approved','rejected')", name="status"),)

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[str] = mapped_column(String(80), default="general")
    subjects: Mapped[list[Any]] = mapped_column(default=list)
    claim_ids: Mapped[list[Any]] = mapped_column(default=list)
    status: Mapped[str] = mapped_column(String(20), default="proposed")
    rank: Mapped[int] = mapped_column(Integer, default=0)
