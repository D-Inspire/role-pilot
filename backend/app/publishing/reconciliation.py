"""Reconcile uncertain publishing outcomes BEFORE any retry (§15 reliability, FR-074)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import audit
from app.core.errors import PolicyViolation, ValidationFailed
from app.integrations.base import PublishError
from app.integrations.registry import adapter_for_account, load_token
from app.models.content import Draft
from app.models.publishing import ConnectedAccount, PublishingAttempt, PublishingJob
from app.notifications.service import notify
from app.publishing.scheduler import compose_text
from app.publishing.worker import _mark_published

RECONCILE_GRACE = timedelta(seconds=90)


def reconcile_job(db: Session, job_id: uuid.UUID, now: datetime | None = None,
                  grace: timedelta = RECONCILE_GRACE) -> dict[str, Any]:
    now = now or datetime.now(UTC)
    job = db.get(PublishingJob, job_id)
    if job is None or job.status != "outcome_unknown":
        return {"status": job.status if job else "missing", "action": "none"}
    draft = db.get(Draft, job.draft_id)
    acct = db.get(ConnectedAccount, job.connected_account_id) if job.connected_account_id else None
    assert draft is not None
    last = db.scalar(select(PublishingAttempt).where(PublishingAttempt.job_id == job.id)
                     .order_by(PublishingAttempt.attempt_number.desc()))
    since = (last.started_at if last else job.created_at) - timedelta(minutes=2)
    if acct is None:
        return {"status": job.status, "action": "needs_user"}
    adapter = adapter_for_account(db, acct)
    text, _ = compose_text(draft)
    try:
        token = load_token(db, acct.token_reference)
        found = adapter.find_publication(token.access_token, acct.external_account_id, text, since)
    except (PublishError, Exception) as exc:
        notify(db, job.user_id, "publishing_failure", "Couldn't confirm whether a post was published",
               "Check the platform and resolve the job manually.", dedup_key=f"reconcile:{job.id}:unverifiable",
               resource_type="publishing_job", resource_id=job.id, severity="warning")
        job.diagnostics = {**(job.diagnostics or {}), "reconcile_error": type(exc).__name__}
        db.commit()
        return {"status": job.status, "action": "needs_user"}
    if found:
        _mark_published(db, job, draft, None, found.external_id, found.url, {"reconciled": True})
        audit.record(db, user_id=job.user_id, event_type="publishing.reconciled", resource_type="publishing_job",
                     resource_id=job.id, actor_type="worker", metadata={"outcome": "found"})
        db.commit()
        return {"status": "published", "action": "marked_published"}
    if last and now - last.started_at < grace:
        return {"status": job.status, "action": "wait"}  # allow platform read-after-write lag
    # Verified absent → safe to retry exactly once more through the normal queue.
    job.status = "scheduled"
    job.next_attempt_at = now
    draft.status = "scheduled"
    audit.record(db, user_id=job.user_id, event_type="publishing.reconciled", resource_type="publishing_job",
                 resource_id=job.id, actor_type="worker", metadata={"outcome": "not_found_requeued"})
    db.commit()
    return {"status": "scheduled", "action": "requeued_after_verification"}


def resolve_manually(db: Session, job: PublishingJob, outcome: str, external_url: str | None,
                     user_id: uuid.UUID) -> PublishingJob:
    if job.status not in ("outcome_unknown", "failed", "manual_pending"):
        raise PolicyViolation(f"Job in '{job.status}' does not need manual resolution")
    draft = db.get(Draft, job.draft_id)
    assert draft is not None
    if outcome == "published":
        if external_url and not external_url.startswith("https://"):
            raise ValidationFailed("external_url must be an https URL")
        _mark_published(db, job, draft, None, external_url or "manual", external_url, {"resolved_by": "user"})
    elif outcome == "not_published":
        if job.status == "manual_pending":
            job.status = "cancelled"
        else:
            job.status, job.next_attempt_at = "scheduled", datetime.now(UTC)
            draft.status = "scheduled"
    else:
        raise ValidationFailed("outcome must be 'published' or 'not_published'")
    audit.record(db, user_id=user_id, event_type="publishing.resolved_manually", resource_type="publishing_job",
                 resource_id=job.id, metadata={"outcome": outcome})
    db.commit()
    return job
