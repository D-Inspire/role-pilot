"""Publishing worker: claims due jobs atomically, re-evaluates policy at execution time, publishes
through the adapter, and records every attempt (FR-064, FR-071, FR-074, §11.4).

The worker enforces pause/approval/authorization itself — a job queued before an emergency pause
can never publish after it.
"""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, cast

from sqlalchemy import CursorResult, or_, select, update
from sqlalchemy.orm import Session

from app.core import audit
from app.core.config import get_settings
from app.core.logging import log_event
from app.integrations.app_credentials import user_credentials
from app.integrations.base import PublishError
from app.integrations.registry import adapter_for_account, load_token
from app.integrations.x import MEDIA_SCOPE
from app.media import images
from app.models.content import Draft
from app.models.publishing import ConnectedAccount, PublishingAttempt, PublishingJob
from app.models.user import User
from app.notifications.service import notify
from app.policy import approval_rules
from app.policy.publishing_rules import (
    account_problem,
    auto_publish_eligibility,
    pause_reason,
    platform_enabled_by_config,
)
from app.publishing.scheduler import compose_text

logger = logging.getLogger(__name__)
LEASE = timedelta(minutes=5)


def due_job_ids(db: Session, now: datetime | None = None) -> list[uuid.UUID]:
    now = now or datetime.now(UTC)
    rows = db.scalars(select(PublishingJob.id).where(
        PublishingJob.status.in_(("queued", "scheduled")),
        or_(PublishingJob.scheduled_at.is_(None), PublishingJob.scheduled_at <= now),
        or_(PublishingJob.next_attempt_at.is_(None), PublishingJob.next_attempt_at <= now),
    ).limit(100))
    return list(rows)


def recover_stale_leases(db: Session, now: datetime | None = None) -> int:
    """A worker that died mid-publish leaves an *uncertain* outcome — never a blind retry."""
    now = now or datetime.now(UTC)
    jobs = db.scalars(select(PublishingJob).where(PublishingJob.status == "publishing",
                                                  PublishingJob.lease_expires_at < now)).all()
    for job in jobs:
        job.status = "outcome_unknown"
        job.last_error_code = "worker_lease_expired"
        job.last_error_message = "Worker stopped during publishing; reconciliation required before retry"
    db.commit()
    return len(jobs)


def _block(db: Session, job: PublishingJob, draft: Draft, code: str, message: str, draft_status: str | None) -> None:
    job.status = "blocked"
    job.last_error_code = code
    job.last_error_message = message
    if draft_status and draft.status in ("publishing", "scheduled", "approved"):
        draft.status = draft_status
    audit.record(db, user_id=job.user_id, event_type="publishing.blocked", resource_type="publishing_job",
                 resource_id=job.id, actor_type="worker", metadata={"code": code, "message": message})


def execute_job(db: Session, job_id: uuid.UUID, now: datetime | None = None) -> PublishingJob | None:
    now = now or datetime.now(UTC)
    job = db.get(PublishingJob, job_id)
    if job is None:
        return None
    user = db.get(User, job.user_id)
    assert user is not None
    # Pause is checked before claiming so paused jobs stay queued untouched until resumed.
    paused = pause_reason(db, user, job.platform)
    if paused:
        job.last_error_code, job.last_error_message = "paused", paused
        db.commit()
        return job
    claimed = cast(CursorResult[Any], db.execute(
        update(PublishingJob)
        .where(PublishingJob.id == job_id, PublishingJob.status.in_(("queued", "scheduled")),
               or_(PublishingJob.scheduled_at.is_(None), PublishingJob.scheduled_at <= now),
               or_(PublishingJob.next_attempt_at.is_(None), PublishingJob.next_attempt_at <= now))
        .values(status="publishing", attempt_count=PublishingJob.attempt_count + 1, lease_expires_at=now + LEASE)
        .execution_options(synchronize_session=False)
    )).rowcount
    db.commit()
    if not claimed:
        return job  # another worker owns it, or it isn't due
    db.refresh(job)
    draft = db.get(Draft, job.draft_id)
    acct = db.get(ConnectedAccount, job.connected_account_id) if job.connected_account_id else None
    assert draft is not None
    # --- execution-time policy re-evaluation ---------------------------------------------
    paused = pause_reason(db, user, job.platform)
    if paused:
        job.status, job.attempt_count = "scheduled", max(0, job.attempt_count - 1)
        job.last_error_code, job.last_error_message = "paused", paused
        db.commit()
        return job
    own_app = bool(acct and not acct.is_sandbox and user_credentials(db, acct.user_id, job.platform))
    if not platform_enabled_by_config(job.platform, own_app):
        _block(db, job, draft, "integration_disabled", "Integration disabled by capability flag", None)
        db.commit()
        return job
    problem = account_problem(acct)
    if problem:
        _block(db, job, draft, "destination_not_authorized", problem, "failed")
        db.commit()
        return job
    if job.content_hash != draft.content_hash:
        _block(db, job, draft, "content_changed", "Draft changed after scheduling; re-approval required",
               "needs_review")
        db.commit()
        return job
    appr = approval_rules.valid_approval(db, draft, acct)
    if appr is None or (job.approval_id and appr.id != job.approval_id and appr.decision == "auto_approved"):
        _block(db, job, draft, "approval_invalid", "Approval missing, stale or invalidated", "needs_review")
        db.commit()
        return job
    if job.trigger == "auto":
        elig = auto_publish_eligibility(db, user, draft, acct, now)
        failing = [r for r in elig.reasons if r != "not_already_published"]
        if failing:
            _block(db, job, draft, "auto_policy_failed", "Auto-publish checks failed: " + ", ".join(failing),
                   "needs_review")
            db.commit()
            return job
    dup = db.scalar(select(PublishingJob).where(PublishingJob.draft_id == draft.id,
                                                PublishingJob.connected_account_id == job.connected_account_id,
                                                PublishingJob.status == "published", PublishingJob.id != job.id))
    if dup:
        job.status, job.last_error_code = "cancelled", "duplicate_prevented"
        db.commit()
        return job
    assert acct is not None
    image = images.attached(draft.image)
    if image and job.platform == "x" and MEDIA_SCOPE not in (acct.granted_permissions or []):
        # Never publish something other than what was approved: no silent text-only fallback.
        _block(db, job, draft, "media_permission_missing",
               "This X connection can't upload photos. Reconnect X (to grant photo uploads) or remove the photo.",
               "failed")
        db.commit()
        return job
    # --- publish -----------------------------------------------------------------------------
    if draft.status != "publishing":
        draft.status = "publishing"
    attempt = PublishingAttempt(job_id=job.id, attempt_number=job.attempt_count, started_at=now)
    db.add(attempt)
    db.commit()
    assert acct is not None
    adapter = adapter_for_account(db, acct)
    text, thread = compose_text(draft)
    try:
        token = load_token(db, acct.token_reference)
        result = adapter.publish(token.access_token, acct.external_account_id, text, thread, job.idempotency_key,
                                 image=image)
    except PublishError as exc:
        _handle_error(db, job, draft, acct, attempt, exc, now)
        db.commit()
        _schedule_reconcile(job)
        return job
    except Exception as exc:  # unknown failure after possibly sending → uncertain
        _handle_error(db, job, draft, acct, attempt,
                      PublishError("uncertain", "unexpected", type(exc).__name__, request_sent=True), now)
        db.commit()
        _schedule_reconcile(job)
        return job
    _mark_published(db, job, draft, attempt, result.external_id, result.url, result.raw)
    db.commit()
    return job


def _schedule_reconcile(job: PublishingJob) -> None:
    if job.status == "outcome_unknown":
        from app.workers.tasks import reconcile_publishing_job

        reconcile_publishing_job.apply_async(args=[str(job.id)], countdown=120)


def _mark_published(db: Session, job: PublishingJob, draft: Draft, attempt: PublishingAttempt | None,
                    external_id: str, url: str | None, raw: dict[str, Any] | None = None) -> None:
    now = datetime.now(UTC)
    job.status, job.external_post_id, job.external_url, job.published_at = "published", external_id, url, now
    job.lease_expires_at = None
    job.last_error_code = job.last_error_message = None
    if raw:
        job.diagnostics = {**(job.diagnostics or {}), "result": raw}
    if attempt:
        attempt.outcome, attempt.finished_at = "published", now
    draft.status = "published"
    audit.record(db, user_id=job.user_id, event_type="publishing.published", resource_type="publishing_job",
                 resource_id=job.id, actor_type="worker", metadata={"external_id": external_id, "url": url})


def _handle_error(db: Session, job: PublishingJob, draft: Draft, acct: ConnectedAccount,
                  attempt: PublishingAttempt, exc: PublishError, now: datetime) -> None:
    s = get_settings()
    attempt.finished_at = datetime.now(UTC)
    attempt.outcome, attempt.error_code, attempt.diagnostics = exc.category, exc.code, exc.diagnostics
    job.last_error_code, job.last_error_category, job.last_error_message = exc.code, exc.category, exc.message
    job.diagnostics = {**(job.diagnostics or {}), "last": exc.diagnostics}
    job.lease_expires_at = None
    log_event(logger, "publish attempt failed", logging.WARNING, job_id=str(job.id), category=exc.category,
              code=exc.code)
    if exc.category == "uncertain":
        job.status = "outcome_unknown"  # reconcile before ANY retry (enqueued after commit)
    elif exc.category == "rate_limited" and job.attempt_count < s.publish_max_attempts:
        job.status, job.next_attempt_at = "scheduled", now + timedelta(seconds=exc.retry_after or 900)
        draft.status = "scheduled"
    elif exc.category == "transient" and not exc.request_sent and job.attempt_count < s.publish_max_attempts:
        job.status, job.next_attempt_at = "scheduled", now + timedelta(seconds=30 * 2 ** job.attempt_count)
        draft.status = "scheduled"
    elif exc.category == "not_supported":
        job.status = "manual_pending"
        draft.status = "failed"
    else:
        job.status = "failed"
        draft.status = "failed"
        if exc.category == "auth":
            acct.authorization_status = "revoked"
            acct.last_error = exc.message
        elif exc.category == "permission":
            acct.authorization_status = "insufficient_permissions"
            acct.last_error = exc.message
    if job.status in ("failed", "outcome_unknown", "manual_pending"):
        notify(db, job.user_id, "publishing_failure",
               "Publishing needs attention" if job.status != "failed" else "A post failed to publish",
               f"{job.platform}: {exc.message}", dedup_key=f"pubjob:{job.id}:{job.status}:{job.attempt_count}",
               resource_type="publishing_job", resource_id=job.id, severity="warning",
               deep_link=f"/published?job={job.id}")
    audit.record(db, user_id=job.user_id, event_type="publishing.attempt_failed", resource_type="publishing_job",
                 resource_id=job.id, actor_type="worker",
                 metadata={"category": exc.category, "code": exc.code, "status": job.status})
