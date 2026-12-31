from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.core.db import Base, EncryptedText, Timestamps, UUIDPk, utcnow


class JobSearchPreferences(UUIDPk, Timestamps, Base):
    __tablename__ = "job_search_preferences"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True
    )
    include_terms: Mapped[list[Any]] = mapped_column(default=list)
    exclude_terms: Mapped[list[Any]] = mapped_column(default=list)
    role_families: Mapped[list[Any]] = mapped_column(default=list)
    seniority: Mapped[list[Any]] = mapped_column(default=list)
    work_types: Mapped[list[Any]] = mapped_column(default=list)  # full_time, part_time, contract, internship
    eligible_regions: Mapped[list[Any]] = mapped_column(default=list)  # e.g. ["worldwide","africa","emea"]
    user_country: Mapped[str | None] = mapped_column(String(80), default=None)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC")
    salary_floor: Mapped[float | None] = mapped_column(Float, default=None)
    salary_currency: Mapped[str | None] = mapped_column(String(3), default=None)
    salary_period: Mapped[str] = mapped_column(String(10), default="year")
    schedule_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    run_times: Mapped[list[Any]] = mapped_column(default=lambda: ["08:00", "18:00"])
    blocked_employers: Mapped[list[Any]] = mapped_column(default=list)
    job_skills: Mapped[list[Any]] = mapped_column(default=list)  # [{skill, evidence[], confidence, source}]
    score_weights: Mapped[dict[str, Any] | None] = mapped_column(default=None)
    learned_adjustments: Mapped[dict[str, Any]] = mapped_column(default=dict)
    notify_min_score: Mapped[int] = mapped_column(Integer, default=60)
    discovery_paused: Mapped[bool] = mapped_column(Boolean, default=False)
    preparation_paused: Mapped[bool] = mapped_column(Boolean, default=False)
    submissions_paused: Mapped[bool] = mapped_column(Boolean, default=False)
    last_manual_run_at: Mapped[datetime | None] = mapped_column(default=None)


class JobSource(UUIDPk, Timestamps, Base):
    __tablename__ = "job_sources"
    __table_args__ = (
        CheckConstraint("terms_review_status IN ('pending','approved','rejected')", name="terms_status"),
        # A source can only be enabled after its terms/authorization review was approved (JOB-003).
        CheckConstraint("enabled = false OR terms_review_status = 'approved'", name="enabled_requires_review"),
    )

    provider_key: Mapped[str] = mapped_column(String(80), unique=True)
    display_name: Mapped[str] = mapped_column(String(160))
    connector_type: Mapped[str] = mapped_column(String(40))
    capabilities_json: Mapped[dict[str, Any]] = mapped_column(default=dict)
    terms_url: Mapped[str | None] = mapped_column(String(2048), default=None)
    terms_review_status: Mapped[str] = mapped_column(String(20), default="pending")
    terms_reviewed_at: Mapped[datetime | None] = mapped_column(default=None)
    terms_review_notes: Mapped[str | None] = mapped_column(Text, default=None)
    authorization_status: Mapped[str] = mapped_column(String(30), default="not_required")
    rate_limit_policy: Mapped[dict[str, Any]] = mapped_column(default=dict)
    config_json: Mapped[dict[str, Any]] = mapped_column(default=dict)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    paused: Mapped[bool] = mapped_column(Boolean, default=False)
    health_status: Mapped[str] = mapped_column(String(20), default="unknown")
    last_success_at: Mapped[datetime | None] = mapped_column(default=None)
    last_error_code: Mapped[str | None] = mapped_column(String(60), default=None)
    last_error_at: Mapped[datetime | None] = mapped_column(default=None)
    last_request_at: Mapped[datetime | None] = mapped_column(default=None)


class JobSourceCheckpoint(UUIDPk, Base):
    __tablename__ = "job_source_checkpoints"
    __table_args__ = (UniqueConstraint("user_id", "source_id"),)

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    source_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("job_sources.id", ondelete="CASCADE"))
    cursor: Mapped[str | None] = mapped_column(Text, default=None)
    last_success_at: Mapped[datetime | None] = mapped_column(default=None)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)


class JobSearchRun(UUIDPk, Base):
    __tablename__ = "job_search_runs"
    __table_args__ = (
        # Idempotent scheduled runs: one run per user/source/slot.
        UniqueConstraint("user_id", "source_id", "slot_key"),
        CheckConstraint("trigger_type IN ('scheduled','manual','command')", name="trigger"),
        CheckConstraint(
            "status IN ('pending','running','completed','failed','skipped','partial')", name="status"
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    source_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("job_sources.id", ondelete="SET NULL"), default=None
    )
    run_group_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    trigger_type: Mapped[str] = mapped_column(String(20))
    slot_key: Mapped[str] = mapped_column(String(120))
    started_at: Mapped[datetime | None] = mapped_column(default=None)
    completed_at: Mapped[datetime | None] = mapped_column(default=None)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    query_snapshot: Mapped[dict[str, Any]] = mapped_column(default=dict)
    cursor_before: Mapped[str | None] = mapped_column(Text, default=None)
    cursor_after: Mapped[str | None] = mapped_column(Text, default=None)
    result_count: Mapped[int] = mapped_column(Integer, default=0)
    new_count: Mapped[int] = mapped_column(Integer, default=0)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    error_summary: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class JobListing(UUIDPk, Timestamps, Base):
    __tablename__ = "job_listings"
    __table_args__ = (
        UniqueConstraint("canonical_url"),
        CheckConstraint(
            "listing_status IN ('open','expired','closed','blocked_suspected_fraud','unknown')", name="status"
        ),
        CheckConstraint("remote_status IN ('remote','hybrid','onsite','unknown')", name="remote"),
    )

    ref_number: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    canonical_url: Mapped[str] = mapped_column(String(2048))
    apply_url: Mapped[str | None] = mapped_column(String(2048), default=None)
    application_domain: Mapped[str | None] = mapped_column(String(255), default=None)
    employer_name: Mapped[str] = mapped_column(String(255))
    employer_domain: Mapped[str | None] = mapped_column(String(255), default=None)
    title: Mapped[str] = mapped_column(String(500))
    description_text: Mapped[str] = mapped_column(Text, default="")
    source_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("job_sources.id", ondelete="SET NULL"), default=None
    )
    external_id: Mapped[str | None] = mapped_column(String(255), default=None)
    remote_status: Mapped[str] = mapped_column(String(20), default="unknown")
    location_text: Mapped[str | None] = mapped_column(Text, default=None)
    eligibility_text: Mapped[str | None] = mapped_column(Text, default=None)  # exact employer wording
    eligibility_status: Mapped[str] = mapped_column(String(30), default="unclear")
    eligible_regions: Mapped[list[Any]] = mapped_column(default=list)
    employment_type: Mapped[str | None] = mapped_column(String(40), default=None)
    seniority: Mapped[str | None] = mapped_column(String(40), default=None)
    compensation_min: Mapped[float | None] = mapped_column(Float, default=None)
    compensation_max: Mapped[float | None] = mapped_column(Float, default=None)
    compensation_currency: Mapped[str | None] = mapped_column(String(3), default=None)
    compensation_period: Mapped[str | None] = mapped_column(String(10), default=None)
    compensation_text: Mapped[str | None] = mapped_column(String(255), default=None)
    posted_at: Mapped[datetime | None] = mapped_column(default=None)
    deadline_at: Mapped[datetime | None] = mapped_column(default=None)
    first_seen_at: Mapped[datetime] = mapped_column(default=utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(default=utcnow)
    last_checked_at: Mapped[datetime] = mapped_column(default=utcnow)
    listing_status: Mapped[str] = mapped_column(String(30), default="open")
    verification_status: Mapped[str] = mapped_column(String(30), default="unverified")
    risk_flags: Mapped[list[Any]] = mapped_column(default=list)
    risk_level: Mapped[str] = mapped_column(String(10), default="low")
    requirements_required: Mapped[list[Any]] = mapped_column(default=list)
    requirements_preferred: Mapped[list[Any]] = mapped_column(default=list)
    skills_required: Mapped[list[Any]] = mapped_column(default=list)
    skills_preferred: Mapped[list[Any]] = mapped_column(default=list)
    content_hash: Mapped[str] = mapped_column(String(64), index=True)
    fingerprint: Mapped[str] = mapped_column(Text, default="")
    title_key: Mapped[str] = mapped_column(String(255), default="", index=True)
    injection_suspected: Mapped[bool] = mapped_column(Boolean, default=False)
    # How a pasted link's details were read (LINK-003): greenhouse | lever | jsonld | html | llm | pasted_text
    extraction_method: Mapped[str | None] = mapped_column(String(20), default=None)
    # Where to email an application (MAIL-001): source_field (e.g. a mailto apply link) | extracted (found in the text)
    contact_email: Mapped[str | None] = mapped_column(String(320), default=None)
    contact_email_source: Mapped[str | None] = mapped_column(String(20), default=None)


class JobListingSource(UUIDPk, Base):
    __tablename__ = "job_listing_sources"
    __table_args__ = (UniqueConstraint("job_listing_id", "source_id", "source_url"),)

    job_listing_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("job_listings.id", ondelete="CASCADE"), index=True
    )
    source_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("job_sources.id", ondelete="SET NULL"), default=None
    )
    source_url: Mapped[str] = mapped_column(String(2048))
    external_id: Mapped[str | None] = mapped_column(String(255), default=None, index=True)
    retrieved_at: Mapped[datetime] = mapped_column(default=utcnow)
    source_excerpt: Mapped[str] = mapped_column(Text, default="")
    source_metadata_json: Mapped[dict[str, Any]] = mapped_column(default=dict)


class JobMatch(UUIDPk, Base):
    __tablename__ = "job_matches"
    __table_args__ = (
        UniqueConstraint("user_id", "job_listing_id"),
        CheckConstraint("status IN ('new','seen','saved','shortlisted','dismissed','applied')", name="status"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    job_listing_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("job_listings.id", ondelete="CASCADE"), index=True
    )
    score: Mapped[float] = mapped_column(Float, default=0.0)
    score_version: Mapped[str] = mapped_column(String(30))
    score_breakdown_json: Mapped[dict[str, Any]] = mapped_column(default=dict)
    matched_skills: Mapped[list[Any]] = mapped_column(default=list)
    adjacent_skills: Mapped[list[Any]] = mapped_column(default=list)
    missing_skills: Mapped[list[Any]] = mapped_column(default=list)
    eligibility_evidence_json: Mapped[dict[str, Any]] = mapped_column(default=dict)
    explanation: Mapped[str] = mapped_column(Text, default="")
    hard_excluded: Mapped[bool] = mapped_column(Boolean, default=False)
    exclusion_reasons: Mapped[list[Any]] = mapped_column(default=list)
    status: Mapped[str] = mapped_column(String(20), default="new")
    feedback: Mapped[str | None] = mapped_column(String(30), default=None)
    feedback_reason: Mapped[str | None] = mapped_column(Text, default=None)
    dismissed_at: Mapped[datetime | None] = mapped_column(default=None)
    notified_at: Mapped[datetime | None] = mapped_column(default=None)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)


class LinkImport(UUIDPk, Timestamps, Base):
    """A job link the user pasted (LINK-010): what happened to it, so a failed fetch can be retried with text."""

    __tablename__ = "link_imports"
    __table_args__ = (
        CheckConstraint("status IN ('needs_text','imported','prepared','failed')", name="status"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    url: Mapped[str] = mapped_column(String(2048))
    canonical_url: Mapped[str] = mapped_column(String(2048))
    status: Mapped[str] = mapped_column(String(20))
    job_listing_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("job_listings.id", ondelete="SET NULL"), default=None
    )
    application_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("applications.id", ondelete="SET NULL"), default=None
    )
    error_code: Mapped[str | None] = mapped_column(String(60), default=None)


class SavedSearch(UUIDPk, Timestamps, Base):
    __tablename__ = "saved_searches"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(160))
    query: Mapped[str] = mapped_column(String(500))
    filters: Mapped[dict[str, Any]] = mapped_column(default=dict)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class VerifiedFact(UUIDPk, Timestamps, Base):
    """Reusable user-provided application facts (JOB-025). Values are encrypted at rest."""

    __tablename__ = "verified_facts"
    __table_args__ = (UniqueConstraint("user_id", "fact_key"),)

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    fact_key: Mapped[str] = mapped_column(String(80))
    label: Mapped[str] = mapped_column(String(160), default="")
    value_enc: Mapped[str] = mapped_column(EncryptedText)
    is_sensitive: Mapped[bool] = mapped_column(Boolean, default=False)
    source: Mapped[str] = mapped_column(String(30), default="user_provided")
    verified_at: Mapped[datetime] = mapped_column(default=utcnow)
