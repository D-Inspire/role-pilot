from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import ORM


class JobPreferencesOut(ORM):
    include_terms: list[Any]
    exclude_terms: list[Any]
    role_families: list[Any]
    seniority: list[Any]
    work_types: list[Any]
    eligible_regions: list[Any]
    user_country: str | None
    timezone: str
    salary_floor: float | None
    salary_currency: str | None
    salary_period: str
    schedule_enabled: bool
    run_times: list[Any]
    blocked_employers: list[Any]
    job_skills: list[Any]
    score_weights: dict[str, Any] | None
    learned_adjustments: dict[str, Any]
    notify_min_score: int
    discovery_paused: bool
    preparation_paused: bool
    submissions_paused: bool
    next_runs: list[str] = Field(default_factory=list)


class JobPreferencesIn(BaseModel):
    include_terms: list[str] | None = Field(default=None, max_length=30)
    exclude_terms: list[str] | None = Field(default=None, max_length=50)
    role_families: list[str] | None = None
    seniority: list[str] | None = None
    work_types: list[str] | None = None
    eligible_regions: list[str] | None = None
    user_country: str | None = Field(default=None, max_length=80)
    timezone: str | None = None
    salary_floor: float | None = None
    salary_currency: str | None = None
    salary_period: str | None = Field(default=None, pattern="^(year|month|week|hour)$")
    schedule_enabled: bool | None = None
    run_times: list[str] | None = None
    blocked_employers: list[str] | None = Field(default=None, max_length=200)
    job_skills: list[dict[str, Any]] | None = None
    score_weights: dict[str, float] | None = None
    notify_min_score: int | None = Field(default=None, ge=0, le=100)


class JobSourceOut(ORM):
    id: uuid.UUID
    provider_key: str
    display_name: str
    connector_type: str
    capabilities_json: dict[str, Any]
    terms_url: str | None
    terms_review_status: str
    terms_reviewed_at: datetime | None
    terms_review_notes: str | None
    authorization_status: str
    rate_limit_policy: dict[str, Any]
    enabled: bool
    paused: bool
    health_status: str
    last_success_at: datetime | None
    last_error_code: str | None
    last_error_at: datetime | None


class TermsReviewIn(BaseModel):
    status: str = Field(pattern="^(approved|rejected|pending)$")
    notes: str = Field(min_length=10, max_length=4000)


class SourceEnableIn(BaseModel):
    enabled: bool


class SourcePauseIn(BaseModel):
    paused: bool = True


class SearchRunIn(BaseModel):
    terms: list[str] | None = Field(default=None, max_length=10)


class SearchRunOut(ORM):
    id: uuid.UUID
    source_id: uuid.UUID | None
    run_group_id: uuid.UUID
    trigger_type: str
    slot_key: str
    started_at: datetime | None
    completed_at: datetime | None
    status: str
    result_count: int
    new_count: int
    attempts: int
    error_summary: str | None
    created_at: datetime


class JobListingOut(ORM):
    id: uuid.UUID
    ref_number: int
    canonical_url: str
    apply_url: str | None
    application_domain: str | None
    employer_name: str
    employer_domain: str | None
    title: str
    remote_status: str
    location_text: str | None
    eligibility_text: str | None
    eligibility_status: str
    eligible_regions: list[Any]
    employment_type: str | None
    seniority: str | None
    compensation_min: float | None
    compensation_max: float | None
    compensation_currency: str | None
    compensation_period: str | None
    compensation_text: str | None
    posted_at: datetime | None
    deadline_at: datetime | None
    first_seen_at: datetime
    last_seen_at: datetime
    last_checked_at: datetime
    listing_status: str
    verification_status: str
    risk_flags: list[Any]
    risk_level: str
    skills_required: list[Any]
    skills_preferred: list[Any]
    injection_suspected: bool
    extraction_method: str | None = None
    contact_email: str | None = None
    contact_email_source: str | None = None


class JobMatchOut(ORM):
    score: float
    score_version: str
    score_breakdown_json: dict[str, Any]
    matched_skills: list[Any]
    adjacent_skills: list[Any]
    missing_skills: list[Any]
    eligibility_evidence_json: dict[str, Any]
    explanation: str
    hard_excluded: bool
    exclusion_reasons: list[Any]
    status: str
    feedback: str | None
    created_at: datetime


class JobSummaryOut(BaseModel):
    listing: JobListingOut
    match: JobMatchOut
    is_new: bool
    application_state: str | None = None


class JobListOut(BaseModel):
    items: list[JobSummaryOut]
    total: int
    page: int
    page_size: int


class ListingSourceOut(ORM):
    source_id: uuid.UUID | None
    source_url: str
    external_id: str | None
    retrieved_at: datetime
    source_excerpt: str


class JobDetailOut(JobSummaryOut):
    description_text: str
    requirements_required: list[Any]
    requirements_preferred: list[Any]
    provenance: list[ListingSourceOut]
    application_id: uuid.UUID | None = None


class DismissIn(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class JobFeedbackIn(BaseModel):
    label: str = Field(pattern="^(relevant|not_relevant|applied|interview|rejected|offer|scam)$")
    reason: str | None = Field(default=None, max_length=500)


class ManualJobIn(BaseModel):
    url: str = Field(max_length=2048)
    text: str | None = Field(default=None, max_length=60000)
    title: str | None = Field(default=None, max_length=500)
    employer: str | None = Field(default=None, max_length=255)


class LinkFieldsIn(BaseModel):
    """The user's corrections from the review step (LINK-004). Blank means "keep what RolePilot read"."""

    title: str | None = Field(default=None, max_length=500)
    employer: str | None = Field(default=None, max_length=255)
    location_text: str | None = Field(default=None, max_length=500)
    employment_type: str | None = Field(default=None, max_length=40)
    compensation_text: str | None = Field(default=None, max_length=255)


class LinkPreviewIn(BaseModel):
    url: str = Field(max_length=2048)
    text: str | None = Field(default=None, max_length=60000)


class LinkImportIn(LinkPreviewIn):
    overrides: LinkFieldsIn | None = None
    prepare: bool = True
    acknowledge_risk: bool = False


class LinkFieldsOut(BaseModel):
    title: str
    employer: str
    location_text: str | None
    employment_type: str | None
    compensation_text: str | None
    apply_url: str | None
    description_excerpt: str
    description_chars: int


class LinkExistingOut(BaseModel):
    job_id: uuid.UUID
    ref_number: int
    application_id: uuid.UUID | None
    application_state: str | None


class LinkPreviewOut(BaseModel):
    status: str  # ready | needs_text
    reason: str | None = None  # login_required | fetch_failed | too_little_text
    message: str | None = None
    url: str
    canonical_url: str
    extraction_method: str | None = None
    fields: LinkFieldsOut | None = None
    field_sources: dict[str, str] = Field(default_factory=dict)
    requirements_required: list[str] = Field(default_factory=list)
    requirements_preferred: list[str] = Field(default_factory=list)
    skills_required: list[str] = Field(default_factory=list)
    remote_status: str | None = None
    eligibility_status: str | None = None
    eligibility_text: str | None = None
    risk_level: str | None = None
    risk_flags: list[dict[str, Any]] = Field(default_factory=list)
    injection_suspected: bool = False
    existing: LinkExistingOut | None = None


class LinkImportOut(BaseModel):
    job_id: uuid.UUID
    ref_number: int
    application_id: uuid.UUID | None
    application_state: str | None
    reused: bool
    overrides_applied: bool
    message: str
    import_id: uuid.UUID


class LinkHistoryOut(BaseModel):
    id: uuid.UUID
    url: str
    status: str  # needs_text | imported | prepared | failed
    error_code: str | None
    job_id: uuid.UUID | None
    title: str | None
    employer: str | None
    application_id: uuid.UUID | None
    application_state: str | None
    updated_at: datetime


class PrepareIn(BaseModel):
    resume_asset_id: uuid.UUID | None = None
    acknowledge_risk: bool = False


class JobsPauseIn(BaseModel):
    scope: str = Field(pattern="^(discovery|preparation|submissions|all)$")
    paused: bool = True


class SavedSearchIn(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    query: str = Field(min_length=1, max_length=500)
    filters: dict[str, Any] = Field(default_factory=dict)
    active: bool = True


class SavedSearchOut(ORM):
    id: uuid.UUID
    name: str
    query: str
    filters: dict[str, Any]
    active: bool
    created_at: datetime


class FactIn(BaseModel):
    fact_key: str = Field(max_length=80)
    value: str = Field(min_length=1, max_length=4000)
    label: str | None = Field(default=None, max_length=160)

    @field_validator("fact_key")
    @classmethod
    def _known_key(cls, v: str) -> str:
        from app.applications.applicant import FIELD_KEYS

        if v not in FIELD_KEYS:
            raise ValueError("unknown fact_key")
        return v


class FactOut(BaseModel):
    fact_key: str
    label: str
    value: str
    is_sensitive: bool
    verified_at: datetime


class ApplicantFieldOut(BaseModel):
    key: str
    label: str
    group: str
    multiline: bool
    hint: str
    sensitive: bool
    value: str
    suggestion: str | None = None


class ApplicantGroupOut(BaseModel):
    key: str
    label: str


class ApplicantOut(BaseModel):
    """Applicant details form: every field, its saved value and any suggestion found in the user's CV."""

    groups: list[ApplicantGroupOut]
    fields: list[ApplicantFieldOut]
    completed: int
    total: int


class ApplicantIn(BaseModel):
    """Bulk save. An empty value removes that detail."""

    values: dict[str, str] = Field(max_length=60)

    @field_validator("values")
    @classmethod
    def _known_keys(cls, v: dict[str, str]) -> dict[str, str]:
        from app.applications.applicant import FIELD_KEYS

        unknown = sorted(set(v) - FIELD_KEYS)
        if unknown:
            raise ValueError(f"unknown fields: {', '.join(unknown)}")
        if any(len(x) > 4000 for x in v.values()):
            raise ValueError("each value must be 4000 characters or fewer")
        return {k: x.strip() for k, x in v.items()}


# ---------------------------------------------------------------- applications --------------------
class PackageOut(ORM):
    id: uuid.UUID
    revision: int
    resume_asset_id: uuid.UUID | None
    resume_text: str
    cover_letter_text: str
    answers_json: list[Any]
    requirement_matrix_json: list[Any]
    unresolved_questions: list[Any]
    checklist: list[Any]
    attachments: list[Any]
    risk_flags: list[Any]
    claim_validation: list[Any]
    package_hash: str
    generation_notes: str | None = None
    status: str
    created_at: datetime


class ApplicationEventOut(ORM):
    event_type: str
    actor_type: str
    event_metadata_redacted: dict[str, Any]
    created_at: datetime


class ApplicationOut(ORM):
    id: uuid.UUID
    job_listing_id: uuid.UUID
    package_id: uuid.UUID | None
    state: str
    destination_url: str | None
    destination_domain: str | None
    submission_mode: str
    origin: str = "discovered"
    recipient_email: str | None = None
    recipient_source: str | None = None
    email_subject: str | None = None
    external_application_id: str | None
    submitted_at: datetime | None
    outcome_status: str
    last_error_code: str | None
    last_error_message: str | None
    required_user_action: str | None
    follow_up_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ApplicationDetailOut(ApplicationOut):
    package: PackageOut | None = None
    events: list[ApplicationEventOut] = Field(default_factory=list)
    listing: JobListingOut | None = None


class RecipientSignalOut(BaseModel):
    code: str  # free_mail | domain_mismatch | listing_high_risk | not_in_job_post
    severity: str  # info | warning | high
    detail: str


class RecipientCandidateOut(BaseModel):
    email: str
    source: str  # source_field | extracted
    excerpt: str
    obfuscated: bool
    signals: list[RecipientSignalOut]


class RecipientInfoOut(BaseModel):
    recipient_email: str | None
    recipient_source: str | None  # source_field | extracted | user
    signals: list[RecipientSignalOut]
    candidates: list[RecipientCandidateOut]
    suggested: str | None
    editable: bool


class RecipientIn(BaseModel):
    """``null`` or blank clears it (the application then falls back to manual handoff)."""

    recipient_email: str | None = Field(default=None, max_length=320)
    # Optional: only applied when sent. Blank or null resets to the default subject.
    email_subject: str | None = Field(default=None, max_length=300)


class PackagePatchIn(BaseModel):
    cover_letter_text: str | None = Field(default=None, max_length=20000)
    resume_text: str | None = Field(default=None, max_length=40000)
    answers: list[dict[str, str]] | None = None
    instruction: str | None = Field(default=None, max_length=500)


class ConfirmSubmitIn(BaseModel):
    confirmation_id: uuid.UUID
    challenge: str = Field(min_length=10, max_length=200)
    job_id: uuid.UUID
    package_hash: str = Field(min_length=64, max_length=64)
    destination_domain: str = Field(max_length=255)
    attachments_hash: str = Field(min_length=64, max_length=64)
    acknowledge_warnings: bool = False


class MarkSubmittedIn(BaseModel):
    reference: str | None = Field(default=None, max_length=255)


class AssetOut(ORM):
    id: uuid.UUID
    asset_type: str
    filename: str
    mime_type: str
    size_bytes: int
    content_hash: str
    is_default_resume: bool
    generated_or_uploaded: str
    created_at: datetime


class CommandIn(BaseModel):
    text: str = Field(min_length=1, max_length=500)


class CommandOut(BaseModel):
    command_id: uuid.UUID
    parsed_intent: str
    target_job_id: str | None
    proposed_action: dict[str, Any]
    required_inputs: list[Any]
    confirmation_required: bool
    policy_result: dict[str, Any]
    clarification_question: str | None
    confidence: float
    status: str
    result: dict[str, Any]
