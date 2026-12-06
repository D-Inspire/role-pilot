from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.common import ORM


class ImportOut(ORM):
    id: uuid.UUID
    provider: str
    source_filename: str
    import_status: str
    progress_percent: int
    conversation_count: int
    message_count: int
    new_message_count: int
    duplicate_count: int
    excluded_count: int
    rejected_count: int
    failed_count: int
    validation_report: dict[str, Any]
    error_message: str | None
    created_at: datetime
    completed_at: datetime | None


class ConversationOut(ORM):
    id: uuid.UUID
    provider: str
    title: str
    created_at_source: datetime | None
    privacy_status: str
    excluded_reason: str | None
    sensitive_categories: list[Any]
    message_count: int
    import_id: uuid.UUID | None


class MessageOut(ORM):
    id: uuid.UUID
    role: str
    content: str
    source_timestamp: datetime | None
    included_in_analysis: bool
    exclusion_reason: str | None
    sensitive_categories: list[Any]
    injection_suspected: bool


class PrivacyIn(BaseModel):
    privacy_status: str = Field(pattern="^(included|excluded)$")
    reason: str | None = Field(default=None, max_length=255)


class MessageInclusionIn(BaseModel):
    included: bool


class BulkDeleteIn(BaseModel):
    conversation_ids: list[uuid.UUID] = Field(min_length=1, max_length=1000)
    confirm: bool = False


class ClaimOut(ORM):
    id: uuid.UUID
    claim_type: str
    subject: str
    category: str
    claim_text: str
    confidence: float
    evidence_references: list[Any]
    verification_status: str
    user_feedback: str | None
    profile_version: int
    is_active: bool


class PillarOut(ORM):
    id: uuid.UUID
    name: str
    description: str
    category: str
    subjects: list[Any]
    status: str
    rank: int


class ProfileVersionOut(ORM):
    version: int
    change_type: str
    change_summary: str
    created_at: datetime


class ProfileOut(BaseModel):
    user: dict[str, Any]
    summary: str
    version: int
    claims: list[ClaimOut]
    pillars: list[PillarOut]
    versions: list[ProfileVersionOut]


class ClaimPatchIn(BaseModel):
    action: str = Field(pattern="^(approve|reject|correct|remove)$")
    claim_text: str | None = Field(default=None, max_length=2000)
    feedback: str | None = Field(default=None, max_length=2000)


class ClaimCreateIn(BaseModel):
    claim_type: str = Field(pattern="^(stated_experience|demonstrated_skill|emerging_interest)$")
    subject: str = Field(min_length=1, max_length=120)
    claim_text: str = Field(min_length=1, max_length=2000)


class PillarPatchIn(BaseModel):
    action: str = Field(pattern="^(approve|reject|edit)$")
    name: str | None = Field(default=None, max_length=160)
    description: str | None = Field(default=None, max_length=2000)


class TopicOut(ORM):
    id: uuid.UUID
    title: str
    angle: str
    angle_type: str
    content_pillar: str
    target_audience: str
    why_it_matters: str
    suggested_format: str
    score: float
    score_breakdown: dict[str, Any]
    research_status: str
    exclusion_reasons: list[Any]
    source_references: list[Any]
    personal_references: list[Any]
    risk_flags: list[Any]
    uncertainty_flags: list[Any]
    publication_date: datetime | None
    event_date: datetime | None
    is_breaking: bool
    parent_topic_id: uuid.UUID | None
    created_at: datetime


class DiscoverIn(BaseModel):
    pillar_ids: list[uuid.UUID] | None = None


class DiscoverOut(BaseModel):
    run_id: str
    created: int
    provider_errors: list[str]
    topics: list[TopicOut]


class TopicActionIn(BaseModel):
    action: str = Field(pattern="^(approve|reject|save)$")


class DraftCreateIn(BaseModel):
    topic_id: uuid.UUID
    platforms: list[str] = Field(min_length=1, max_length=3)
    tone: str | None = Field(default=None, pattern="^(thoughtful|practical|conversational|authoritative)$")
    length: str | None = Field(default=None, pattern="^(short|medium|long)$")
    reading_level: str | None = Field(default=None, pattern="^(general|professional|expert)$")
    audience: str | None = Field(default=None, max_length=255)
    hook_variant: int = Field(default=0, ge=0, le=10)


class DraftImageOut(BaseModel):
    """A real, openly licensed photo attached to a post — or ``status="none"`` with the reason."""

    status: str  # attached | none
    reason: str | None = None
    query: str | None = None
    provider: str | None = None
    id: str | None = None
    title: str | None = None
    image_url: str | None = None
    thumbnail_url: str | None = None
    page_url: str | None = None
    creator: str | None = None
    license: str | None = None
    license_url: str | None = None
    source: str | None = None
    credit: str | None = None
    requires_attribution: bool | None = None
    alt: str | None = None
    width: int | None = None
    height: int | None = None
    selected: str | None = None  # auto | user


class ImagePickIn(BaseModel):
    provider: str = Field(min_length=1, max_length=40)
    id: str = Field(min_length=1, max_length=200)


class DraftOut(ORM):
    id: uuid.UUID
    topic_id: uuid.UUID | None
    variant_group: uuid.UUID
    platform: str
    category: str
    angle: str
    hook: str
    content: str
    thread_parts: list[Any]
    hashtags: list[Any]
    revision_number: int
    content_hash: str
    risk_level: str
    risk_flags: list[Any]
    verification_status: str
    verification_results: list[Any]
    approval_requirement: str
    status: str
    source_references: list[Any]
    personal_references: list[Any]
    generation_model: str
    prompt_version: str
    tone: str
    length: str
    reading_level: str
    audience: str
    scheduled_at: datetime | None
    created_at: datetime
    updated_at: datetime
    character_count: dict[str, int] | None = None
    image: DraftImageOut | None = None


class RevisionOut(ORM):
    revision_number: int
    hook: str
    content: str
    content_hash: str
    change_source: str
    change_note: str | None
    created_at: datetime


class ApprovalOut(ORM):
    id: uuid.UUID
    decision: str
    reason: str | None
    approved_revision: int
    platform: str
    connected_account_id: uuid.UUID | None
    policy_version: int
    invalidated_at: datetime | None
    invalidation_reason: str | None
    created_at: datetime


class PublishingJobOut(ORM):
    id: uuid.UUID
    draft_id: uuid.UUID
    connected_account_id: uuid.UUID | None
    platform: str
    trigger: str
    scheduled_at: datetime | None
    status: str
    attempt_count: int
    revision_number: int
    external_post_id: str | None
    external_url: str | None
    last_error_code: str | None
    last_error_category: str | None
    last_error_message: str | None
    published_at: datetime | None
    created_at: datetime


class DraftDetailOut(DraftOut):
    revisions: list[RevisionOut] = Field(default_factory=list)
    approvals: list[ApprovalOut] = Field(default_factory=list)
    jobs: list[PublishingJobOut] = Field(default_factory=list)
    valid_approval_id: uuid.UUID | None = None


class DraftPatchIn(BaseModel):
    hook: str | None = Field(default=None, max_length=1000)
    content: str | None = Field(default=None, max_length=63000)
    thread_parts: list[str] | None = Field(default=None, max_length=8)
    hashtags: list[str] | None = Field(default=None, max_length=5)
    note: str | None = Field(default=None, max_length=500)


class RegenerateIn(BaseModel):
    feedback: str | None = Field(default=None, max_length=1000)
    hook_variant: int | None = Field(default=None, ge=0, le=10)


class ApproveIn(BaseModel):
    revision: int = Field(ge=1)
    connected_account_id: uuid.UUID | None = None
    reason: str | None = Field(default=None, max_length=1000)
    acknowledge_risks: bool = False


class RejectIn(BaseModel):
    reason: str | None = Field(default=None, max_length=1000)


class ScheduleIn(BaseModel):
    connected_account_id: uuid.UUID
    scheduled_at: datetime | None = None


class ScheduleOut(BaseModel):
    job: PublishingJobOut
    warnings: list[str]


class CancelIn(BaseModel):
    scope: str = Field(default="schedule", pattern="^(schedule|draft)$")


class FeedbackIn(BaseModel):
    rating: int | None = Field(default=None, ge=1, le=5)
    label: str | None = Field(default=None, max_length=40)
    comment: str | None = Field(default=None, max_length=2000)


class ManualPublishIn(BaseModel):
    external_url: str | None = Field(default=None, max_length=2048)


class PolicyIn(BaseModel):
    mode: str | None = Field(default=None, pattern="^(manual|conditional|hybrid)$")
    auto_publish_enabled: bool | None = None
    auto_platforms: list[str] | None = None
    auto_categories: list[str] | None = None
    routine_categories: list[str] | None = None
    auto_pillars: list[str] | None = None
    auto_windows: list[dict[str, Any]] | None = None
    max_auto_risk: str | None = Field(default=None, pattern="^(low|medium)$")


class PauseIn(BaseModel):
    paused: bool = True
    platform: str | None = Field(default=None, pattern="^(linkedin|facebook|x)$")


class ResolveJobIn(BaseModel):
    outcome: str = Field(pattern="^(published|not_published)$")
    external_url: str | None = Field(default=None, max_length=2048)


class AccountOut(ORM):
    id: uuid.UUID
    platform: str
    account_type: str
    external_account_id: str
    display_name: str
    authorization_status: str
    granted_permissions: list[Any]
    status: str
    is_sandbox: bool
    token_expires_at: datetime | None
    last_verified_at: datetime | None
    last_error: str | None


class AccountStatusIn(BaseModel):
    status: str = Field(pattern="^(enabled|paused|disabled)$")


class AppCredentialsIn(BaseModel):
    """A user's own developer app for one platform. Stored encrypted; never returned by the API."""

    client_id: str = Field(min_length=1, max_length=255)
    client_secret: str | None = Field(default=None, max_length=1024)
