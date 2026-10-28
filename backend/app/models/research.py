from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, Float, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.core.db import Base, Timestamps, UUIDPk, utcnow

TOPIC_STATUSES = ("candidate", "approved", "rejected", "saved", "excluded", "duplicate", "used")


class ResearchSource(UUIDPk, Base):
    __tablename__ = "research_sources"
    __table_args__ = (UniqueConstraint("user_id", "url"),)

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    url: Mapped[str] = mapped_column(String(2048))
    domain: Mapped[str] = mapped_column(String(255), index=True)
    title: Mapped[str] = mapped_column(String(500))
    publisher: Mapped[str | None] = mapped_column(String(255), default=None)
    published_at: Mapped[datetime | None] = mapped_column(default=None)  # when the article was published
    event_date: Mapped[datetime | None] = mapped_column(default=None)  # when the described event happened
    retrieved_at: Mapped[datetime] = mapped_column(default=utcnow)
    excerpt: Mapped[str] = mapped_column(Text, default="")
    provider: Mapped[str] = mapped_column(String(40))
    reliability: Mapped[str] = mapped_column(String(20), default="unknown")
    injection_suspected: Mapped[bool] = mapped_column(Boolean, default=False)
    discussion_signal: Mapped[float] = mapped_column(Float, default=0.0)
    content_hash: Mapped[str] = mapped_column(String(64))


class ResearchTopic(UUIDPk, Timestamps, Base):
    __tablename__ = "research_topics"
    __table_args__ = (
        CheckConstraint(
            "research_status IN ('candidate','approved','rejected','saved','excluded','duplicate','used')",
            name="status",
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(500))
    angle: Mapped[str] = mapped_column(Text)
    angle_type: Mapped[str] = mapped_column(String(40))
    content_pillar: Mapped[str] = mapped_column(String(160))
    pillar_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("content_pillars.id", ondelete="SET NULL"), default=None
    )
    target_audience: Mapped[str] = mapped_column(String(255), default="")
    why_it_matters: Mapped[str] = mapped_column(Text, default="")
    suggested_format: Mapped[str] = mapped_column(String(60), default="post")
    score: Mapped[float] = mapped_column(Float, default=0.0)
    score_breakdown: Mapped[dict[str, Any]] = mapped_column(default=dict)
    research_status: Mapped[str] = mapped_column(String(20), default="candidate")
    exclusion_reasons: Mapped[list[Any]] = mapped_column(default=list)
    source_references: Mapped[list[Any]] = mapped_column(default=list)
    personal_references: Mapped[list[Any]] = mapped_column(default=list)
    risk_flags: Mapped[list[Any]] = mapped_column(default=list)
    uncertainty_flags: Mapped[list[Any]] = mapped_column(default=list)
    publication_date: Mapped[datetime | None] = mapped_column(default=None)
    event_date: Mapped[datetime | None] = mapped_column(default=None)
    is_breaking: Mapped[bool] = mapped_column(Boolean, default=False)
    fingerprint: Mapped[str] = mapped_column(Text, default="")
    discovery_run_id: Mapped[str | None] = mapped_column(String(64), default=None)
    parent_topic_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, default=None)
