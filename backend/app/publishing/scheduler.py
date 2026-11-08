"""Scheduling, cancellation, rescheduling and conditional auto-queueing (FR-065, §11)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import audit
from app.core.errors import ConflictError, NotFoundError, PolicyViolation, ValidationFailed
from app.media import images
from app.models.content import Draft
from app.models.publishing import ConnectedAccount, PublishingJob
from app.models.user import User
from app.policy import approval_rules
from app.policy.publishing_rules import account_problem, auto_publish_eligibility, get_policy, within_window
from app.policy.state_machine import transition
from app.publishing.idempotency import job_key


def compose_text(draft: Draft) -> tuple[str, list[str]]:
    if draft.platform == "x":
        parts = draft.thread_parts or []
        return (parts[0] if parts else f"{draft.hook}\n{draft.content}".strip()), parts
    text = f"{draft.hook}\n\n{draft.content}".strip()
    photo = images.attached(draft.image)
    if photo and photo.get("requires_attribution"):
        text = f"{text}\n\n{photo['credit']}"  # the licence requires credit (X only gets credit-free photos)
    return text, []


def _owned_account(db: Session, user: User, account_id: uuid.UUID, platform: str) -> ConnectedAccount:
    acct = db.get(ConnectedAccount, account_id)
    if acct is None or acct.user_id != user.id:
        raise NotFoundError("Connected account not found")
    if acct.platform != platform:
        raise ValidationFailed("Destination account platform does not match the draft")
    return acct


def _upsert_job(db: Session, user: User, draft: Draft, acct: ConnectedAccount, approval_id: uuid.UUID,
                when: datetime | None, trigger: str) -> PublishingJob:
    key = job_key(draft.id, acct.id, draft.content_hash)
    job = db.scalar(select(PublishingJob).where(PublishingJob.idempotency_key == key))
    if job is not None:
        if job.status == "published":
            raise ConflictError("This exact content was already published to this account", code="already_published")
        if job.status in ("publishing", "outcome_unknown"):
            raise ConflictError("A publication attempt is in progress or awaiting reconciliation",
                                code="publication_in_progress")
    else:
        job = PublishingJob(user_id=user.id, draft_id=draft.id, connected_account_id=acct.id, platform=draft.platform,
                            idempotency_key=key, content_hash=draft.content_hash,
                            revision_number=draft.revision_number)
        db.add(job)
    job.approval_id = approval_id
    job.trigger = trigger
    job.scheduled_at = when
    job.status = "scheduled" if when and when > datetime.now(UTC) else "queued"
    job.next_attempt_at = None
    job.last_error_code = job.last_error_message = None
    db.flush()
    return job


def schedule(db: Session, user: User, draft: Draft, account_id: uuid.UUID, when: datetime | None) -> dict[str, Any]:
    if draft.status not in ("approved", "scheduled", "failed"):
        raise PolicyViolation("Only approved drafts can be scheduled", code="approval_required",
                              details={"status": draft.status})
    acct = _owned_account(db, user, account_id, draft.platform)
    problem = account_problem(acct)
    if problem:
        raise PolicyViolation(problem, code="destination_not_authorized")
    appr = approval_rules.valid_approval(db, draft, acct)
    if appr is None:
        raise PolicyViolation("No valid approval for this revision and destination", code="approval_required")
    if appr.connected_account_id is None:
        appr.connected_account_id = acct.id  # bind the approval to the explicitly chosen destination
    if when is not None and when.tzinfo is None:
        when = when.replace(tzinfo=UTC)
    warnings: list[str] = []
    target = when or datetime.now(UTC)
    if not within_window(user.publishing_windows or [], user.excluded_days or [], user.timezone, target):
        warnings.append("Scheduled time is outside your preferred publishing windows or on an excluded day")
    job = _upsert_job(db, user, draft, acct, appr.id, when, "manual")
    if draft.status != "scheduled":
        transition(draft, "scheduled")
    draft.scheduled_at = when
    audit.record(db, user_id=user.id, event_type="publishing.scheduled", resource_type="publishing_job",
                 resource_id=job.id, metadata={"draft": str(draft.id), "account": str(acct.id),
                                               "at": when.isoformat() if when else "now"})
    db.commit()
    if job.status == "queued":
        enqueue(job.id)
    return {"job": job, "warnings": warnings}


def enqueue(job_id: uuid.UUID) -> None:
    from app.workers.tasks import run_publishing_job

    run_publishing_job.delay(str(job_id))


def cancel(db: Session, user: User, draft: Draft, scope: str) -> dict[str, Any]:
    if scope not in ("schedule", "draft"):
        raise ValidationFailed("scope must be 'schedule' or 'draft'")
    jobs = db.scalars(select(PublishingJob).where(PublishingJob.draft_id == draft.id,
                                                  PublishingJob.status.in_(("queued", "scheduled", "blocked"))))
    cancelled = 0
    for job in jobs:
        job.status = "cancelled"
        job.last_error_code = "cancelled_by_user"
        cancelled += 1
    in_flight = db.scalar(select(PublishingJob.id).where(PublishingJob.draft_id == draft.id,
                                                         PublishingJob.status == "publishing")) is not None
    if scope == "draft":
        if draft.status in ("published",):
            raise PolicyViolation("Published drafts cannot be cancelled")
        if draft.status != "publishing":
            transition(draft, "cancelled")
    elif draft.status == "scheduled":
        transition(draft, "approved")
    draft.scheduled_at = None
    audit.record(db, user_id=user.id, event_type="publishing.cancelled", resource_type="draft", resource_id=draft.id,
                 metadata={"scope": scope, "jobs_cancelled": cancelled, "in_flight": in_flight})
    db.commit()
    return {"jobs_cancelled": cancelled, "in_flight_not_cancellable": in_flight}


def next_allowed_slot(user: User, windows: list[dict[str, Any]], now: datetime) -> datetime | None:
    t = now
    for _ in range(7 * 24 * 4):  # search the next 7 days in 15-minute steps
        if within_window(windows, user.excluded_days or [], user.timezone, t):
            return t
        t += timedelta(minutes=15)
    return None


def try_auto_queue(db: Session, user: User, draft: Draft) -> bool:
    """Conditional automatic publishing. Returns True only when every §11.2 check passes."""
    policy = get_policy(db, user)
    if not policy.auto_publish_enabled:
        return False
    accounts = db.scalars(select(ConnectedAccount).where(ConnectedAccount.user_id == user.id,
                                                         ConnectedAccount.platform == draft.platform,
                                                         ConnectedAccount.status == "enabled",
                                                         ConnectedAccount.authorization_status == "connected")).all()
    acct = accounts[0] if accounts else None
    now = datetime.now(UTC)
    windows = policy.auto_windows or user.publishing_windows or []
    slot = next_allowed_slot(user, windows, now) if acct else None
    elig = auto_publish_eligibility(db, user, draft, acct, slot or now)
    audit.record(db, user_id=user.id, event_type="policy.auto_publish_decision", resource_type="draft",
                 resource_id=draft.id, actor_type="policy",
                 metadata={"eligible": elig.eligible and acct is not None, "failed_checks": elig.reasons})
    if not elig.eligible or acct is None or slot is None:
        return False
    appr = approval_rules.auto_approve(db, user, draft, acct)
    transition(draft, "scheduled")
    draft.scheduled_at = slot
    job = _upsert_job(db, user, draft, acct, appr.id, slot, "auto")
    db.flush()
    if job.status == "queued":
        db.commit()
        enqueue(job.id)
    return True
