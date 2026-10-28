"""Publishing policy, emergency controls and job history (Module F/G, §11.4)."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.core import audit
from app.core.deps import DB, CurrentUser, get_owned
from app.core.errors import ValidationFailed
from app.models.publishing import PublishingAttempt, PublishingJob
from app.policy.publishing_rules import bump_policy_version, get_policy, policy_summary
from app.publishing.reconciliation import reconcile_job, resolve_manually
from app.schemas.content import PauseIn, PolicyIn, PublishingJobOut, ResolveJobIn

router = APIRouter(tags=["publishing"])


@router.get("/publishing/policy")
def read_policy(db: DB, user: CurrentUser) -> dict[str, Any]:
    return policy_summary(db, user)


@router.put("/publishing/policy")
def update_policy(body: PolicyIn, db: DB, user: CurrentUser) -> dict[str, Any]:
    p = get_policy(db, user)
    data = body.model_dump(exclude_unset=True)
    if data.get("auto_publish_enabled") and (data.get("mode") or p.mode) == "manual":
        raise ValidationFailed("Choose 'conditional' or 'hybrid' mode to enable automatic publishing")
    if data.get("auto_publish_enabled") and not (data.get("auto_platforms") or p.auto_platforms):
        raise ValidationFailed("Select at least one platform for automatic publishing")
    onboarding = user.onboarding_state or {}
    if data.get("auto_publish_enabled") and not onboarding.get("completed"):
        raise ValidationFailed("Automatic publishing can't be enabled during onboarding", code="onboarding_incomplete")
    for platform in data.get("auto_platforms") or []:
        if platform not in ("linkedin", "facebook", "x"):
            raise ValidationFailed(f"Unknown platform '{platform}'")
    for k, v in data.items():
        setattr(p, k, v)
    bump_policy_version(p)  # invalidates auto-approvals issued under the previous policy
    audit.record(db, user_id=user.id, event_type="publishing.policy_updated", resource_type="publishing_policy",
                 resource_id=p.id, metadata={"fields": sorted(data), "version": p.policy_version})
    db.commit()
    return policy_summary(db, user)


@router.post("/publishing/pause")
def pause(body: PauseIn, db: DB, user: CurrentUser) -> dict[str, Any]:
    """Emergency control. Enforced by the API *and* by workers at execution time."""
    p = get_policy(db, user)
    if body.platform:
        current = set(p.paused_platforms or [])
        current = current | {body.platform} if body.paused else current - {body.platform}
        p.paused_platforms = sorted(current)
    else:
        p.publishing_paused = body.paused
    held = db.scalars(select(PublishingJob).where(PublishingJob.user_id == user.id,
                                                  PublishingJob.status.in_(("queued", "scheduled")))).all()
    in_flight = db.scalars(select(PublishingJob).where(PublishingJob.user_id == user.id,
                                                       PublishingJob.status == "publishing")).all()
    audit.record(db, user_id=user.id, event_type="publishing.paused" if body.paused else "publishing.resumed",
                 resource_type="publishing_policy", resource_id=p.id, metadata={"platform": body.platform})
    db.commit()
    return {**policy_summary(db, user), "queued_jobs_held": len(held) if body.paused else 0,
            "in_flight_jobs": len(in_flight),
            "note": "Jobs already sending to a platform may complete; their real outcome will be reported."
            if in_flight and body.paused else ""}


@router.get("/publishing/jobs", response_model=list[PublishingJobOut])
def list_jobs(db: DB, user: CurrentUser, status: list[str] | None = Query(default=None),
              limit: int = Query(default=100, le=500)) -> list[PublishingJob]:
    stmt = select(PublishingJob).where(PublishingJob.user_id == user.id)
    if status:
        stmt = stmt.where(PublishingJob.status.in_(status))
    return list(db.scalars(stmt.order_by(PublishingJob.created_at.desc()).limit(limit)))


@router.get("/publishing/jobs/{job_id}/attempts")
def attempts(job_id: uuid.UUID, db: DB, user: CurrentUser) -> list[dict[str, Any]]:
    job = get_owned(db, PublishingJob, job_id, user)
    return [{"attempt": a.attempt_number, "started_at": a.started_at, "finished_at": a.finished_at,
             "outcome": a.outcome, "error_code": a.error_code, "diagnostics": a.diagnostics}
            for a in db.scalars(select(PublishingAttempt).where(PublishingAttempt.job_id == job.id)
                                .order_by(PublishingAttempt.attempt_number))]


@router.post("/publishing/jobs/{job_id}/reconcile")
def reconcile(job_id: uuid.UUID, db: DB, user: CurrentUser) -> dict[str, Any]:
    job = get_owned(db, PublishingJob, job_id, user)
    from datetime import timedelta

    return reconcile_job(db, job.id, grace=timedelta(0))


@router.post("/publishing/jobs/{job_id}/resolve", response_model=PublishingJobOut)
def resolve(job_id: uuid.UUID, body: ResolveJobIn, db: DB, user: CurrentUser) -> PublishingJob:
    job = get_owned(db, PublishingJob, job_id, user)
    return resolve_manually(db, job, body.outcome, body.external_url, user.id)
