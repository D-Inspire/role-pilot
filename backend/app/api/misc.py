"""Analytics, notifications, dashboard, onboarding, audit log and privacy/data-rights endpoints."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any, cast

from fastapi import APIRouter, Query
from sqlalchemy import CursorResult, delete, func, select

from app.analytics.evaluation import quality_report
from app.analytics.metrics import cost_summary, overview
from app.core import audit
from app.core.deps import DB, CurrentUser, get_owned
from app.core.errors import ValidationFailed
from app.models.applications import Application, JobReminder
from app.models.content import Draft
from app.models.imports import Conversation
from app.models.jobs import JobListing, JobMatch, JobSearchRun, JobSource
from app.models.knowledge import ContentPillar, ProfileClaim
from app.models.publishing import ConnectedAccount, PublishingJob
from app.models.research import ResearchTopic
from app.models.system import AuditEvent, Notification
from app.policy.publishing_rules import policy_summary
from app.schemas.common import AuditEventOut, Message, NotificationOut

router = APIRouter()


@router.get("/analytics/overview", tags=["analytics"])
def analytics_overview(db: DB, user: CurrentUser) -> dict[str, Any]:
    return overview(db, user)


@router.get("/analytics/quality", tags=["analytics"])
def analytics_quality(db: DB, user: CurrentUser) -> dict[str, Any]:
    return quality_report(db, user)


@router.get("/analytics/costs", tags=["analytics"])
def analytics_costs(db: DB, user: CurrentUser) -> dict[str, Any]:
    return cost_summary(db, user)


@router.get("/notifications", response_model=list[NotificationOut], tags=["notifications"])
def list_notifications(db: DB, user: CurrentUser, unread_only: bool = False,
                       limit: int = Query(default=50, le=200)) -> list[Notification]:
    stmt = select(Notification).where(Notification.user_id == user.id)
    if unread_only:
        stmt = stmt.where(Notification.read_at.is_(None))
    return list(db.scalars(stmt.order_by(Notification.created_at.desc()).limit(limit)))


@router.post("/notifications/{notification_id}/read", response_model=NotificationOut, tags=["notifications"])
def mark_read(notification_id: uuid.UUID, db: DB, user: CurrentUser) -> Notification:
    n = get_owned(db, Notification, notification_id, user)
    n.read_at = n.read_at or datetime.now(UTC)
    if n.item_status == "new":
        n.item_status = "seen"
    db.commit()
    return n


@router.post("/notifications/read-all", response_model=Message, tags=["notifications"])
def mark_all_read(db: DB, user: CurrentUser) -> Message:
    for n in db.scalars(select(Notification).where(Notification.user_id == user.id, Notification.read_at.is_(None))):
        n.read_at = datetime.now(UTC)
    db.commit()
    return Message(message="All notifications marked as read")


@router.get("/dashboard", tags=["dashboard"])
def dashboard(db: DB, user: CurrentUser) -> dict[str, Any]:
    """Cards for web + mobile Home (§6.2, §B.7.1, D.2.1)."""
    from app.jobs.scheduler import next_runs
    from app.jobs.service import get_preferences

    now = datetime.now(UTC)
    upcoming = db.scalars(select(Draft).where(Draft.user_id == user.id, Draft.status == "scheduled")
                          .order_by(Draft.scheduled_at).limit(5)).all()
    awaiting = db.scalar(select(func.count()).select_from(Draft).where(Draft.user_id == user.id,
                                                                     Draft.status == "needs_review")) or 0
    new_topics = db.scalar(select(func.count()).select_from(ResearchTopic).where(
        ResearchTopic.user_id == user.id, ResearchTopic.research_status == "candidate")) or 0
    failures = db.scalars(select(PublishingJob).where(PublishingJob.user_id == user.id, PublishingJob.status.in_(
        ("failed", "outcome_unknown", "blocked", "manual_pending"))).order_by(PublishingJob.updated_at.desc()).limit(5)).all()
    accounts = db.scalars(select(ConnectedAccount).where(ConnectedAccount.user_id == user.id)).all()
    prefs = get_preferences(db, user)
    last_run = db.scalar(select(JobSearchRun).where(JobSearchRun.user_id == user.id)
                         .order_by(JobSearchRun.created_at.desc()))
    new_matches = db.scalar(select(func.count()).select_from(JobMatch).where(
        JobMatch.user_id == user.id, JobMatch.status == "new", JobMatch.hard_excluded.is_(False))) or 0
    top = db.execute(select(JobMatch, JobListing).join(JobListing, JobListing.id == JobMatch.job_listing_id)
                     .where(JobMatch.user_id == user.id, JobMatch.hard_excluded.is_(False),
                            JobMatch.status != "dismissed").order_by(JobMatch.score.desc()).limit(5)).all()
    apps = db.scalars(select(Application).where(Application.user_id == user.id)).all()
    deadlines = db.execute(select(JobReminder, JobListing).join(Application, Application.id == JobReminder.application_id)
                           .join(JobListing, JobListing.id == Application.job_listing_id)
                           .where(JobReminder.user_id == user.id, JobReminder.reminder_type == "deadline",
                                  JobReminder.status == "pending").limit(5)).all()
    sources = db.scalars(select(JobSource).where(JobSource.enabled.is_(True))).all()
    published_7d = db.scalar(select(func.count()).select_from(PublishingJob).where(
        PublishingJob.user_id == user.id, PublishingJob.status == "published")) or 0
    unread = db.scalar(select(func.count()).select_from(Notification).where(
        Notification.user_id == user.id, Notification.read_at.is_(None))) or 0
    return {
        "generated_at": now.isoformat(),
        "automation": policy_summary(db, user),
        "jobs_controls": {"discovery_paused": prefs.discovery_paused, "preparation_paused": prefs.preparation_paused,
                          "submissions_paused": prefs.submissions_paused},
        "upcoming_posts": [{"id": str(d.id), "platform": d.platform, "hook": d.hook[:120],
                            "scheduled_at": d.scheduled_at} for d in upcoming],
        "drafts_awaiting_approval": awaiting,
        "new_topics": new_topics,
        "publishing_failures": [{"id": str(j.id), "platform": j.platform, "status": j.status,
                                 "error": j.last_error_message, "draft_id": str(j.draft_id)} for j in failures],
        "accounts": [{"id": str(a.id), "platform": a.platform, "display_name": a.display_name,
                      "authorization_status": a.authorization_status, "status": a.status, "sandbox": a.is_sandbox}
                     for a in accounts],
        "performance": {"published_total": published_7d},
        "jobs": {
            "new_matches": new_matches,
            "top_matches": [{"id": str(li.id), "ref": f"J-{li.ref_number}", "title": li.title,
                             "employer": li.employer_name, "score": m.score} for m, li in top],
            "applications_awaiting_review": sum(1 for a in apps if a.state == "ready_for_review"),
            "applications_in_progress": sum(1 for a in apps if a.state in ("confirmed_for_submission", "submitting",
                                                                           "needs_user_action", "outcome_unknown")),
            "deadlines": [{"application_id": str(r.application_id), "ref": f"J-{li.ref_number}",
                           "deadline_at": li.deadline_at} for r, li in deadlines],
            "source_health": [{"provider_key": s.provider_key, "display_name": s.display_name,
                               "health": s.health_status, "paused": s.paused} for s in sources],
            "last_search": {"at": last_run.created_at if last_run else None,
                            "status": last_run.status if last_run else None},
            "next_searches": next_runs(prefs) if prefs.schedule_enabled and not prefs.discovery_paused else [],
        },
        "unread_notifications": unread,
        "onboarding": user.onboarding_state or {},
    }


@router.post("/onboarding/complete", tags=["dashboard"])
def complete_onboarding(db: DB, user: CurrentUser) -> dict[str, Any]:
    state = dict(user.onboarding_state or {})
    missing = [k for k in ("profile_generated", "pillars_approved") if not state.get(k)]
    if missing:
        raise ValidationFailed("Finish onboarding steps first", code="onboarding_incomplete",
                               details={"missing": missing})
    state["completed"] = True
    state["completed_at"] = datetime.now(UTC).isoformat()
    user.onboarding_state = state
    db.commit()
    return {"onboarding": state, "note": "Automatic publishing remains OFF until you enable it in Settings."}


@router.get("/audit", response_model=list[AuditEventOut], tags=["audit"])
def audit_log(db: DB, user: CurrentUser, resource_type: str | None = None, resource_id: str | None = None,
              limit: int = Query(default=100, le=500)) -> list[AuditEvent]:
    stmt = select(AuditEvent).where(AuditEvent.user_id == user.id)
    if resource_type:
        stmt = stmt.where(AuditEvent.resource_type == resource_type)
    if resource_id:
        stmt = stmt.where(AuditEvent.resource_id == resource_id)
    return list(db.scalars(stmt.order_by(AuditEvent.created_at.desc()).limit(limit)))


@router.get("/privacy/summary", tags=["privacy"])
def privacy_summary(db: DB, user: CurrentUser) -> dict[str, Any]:
    from app.core.config import get_settings

    s = get_settings()
    return {
        "stored": {
            "conversations": db.scalar(select(func.count()).select_from(Conversation).where(
                Conversation.user_id == user.id, Conversation.deleted_at.is_(None))) or 0,
            "profile_claims": db.scalar(select(func.count()).select_from(ProfileClaim).where(
                ProfileClaim.user_id == user.id)) or 0,
            "drafts": db.scalar(select(func.count()).select_from(Draft).where(Draft.user_id == user.id)) or 0,
        },
        "providers_receiving_data": {
            "ai": ", ".join(p for p in dict.fromkeys([s.ai_provider, *s.ai_fallback_providers]) if p != "local")
                  or "none (local templates)",
            "embeddings": s.embedding_provider if s.embedding_provider != "local" else "none (local)",
            "research": s.research_providers,
            "what_is_sent": "Only short, redacted excerpts and topic/source summaries — never whole exports, "
                            "credentials, CV files or sensitive application answers.",
        },
        "retention": "Imports are deleted from staging immediately after processing. Deleted data is purged from "
                     "backups within the documented retention window (see SECURITY.md).",
    }


@router.post("/privacy/delete-derived", tags=["privacy"])
def delete_derived(db: DB, user: CurrentUser, confirm: bool = False) -> dict[str, Any]:
    """Remove derived knowledge (claims, pillars, chunks/embeddings, topics) but keep imports."""
    if not confirm:
        raise ValidationFailed("This deletes your generated profile and knowledge base; set confirm=true",
                               code="confirm_required")
    from app.models.knowledge import KnowledgeChunk, ProfileVersion

    counts = {}
    for model in (KnowledgeChunk, ProfileClaim, ContentPillar, ProfileVersion):
        res = cast(CursorResult[Any], db.execute(delete(model).where(model.user_id == user.id)))
        counts[model.__tablename__] = res.rowcount
    audit.record(db, user_id=user.id, event_type="privacy.derived_deleted", resource_type="user", resource_id=user.id,
                 metadata=counts)
    state = dict(user.onboarding_state or {})
    state.pop("profile_generated", None)
    state.pop("pillars_approved", None)
    user.onboarding_state = state
    db.commit()
    return {"deleted": counts}
