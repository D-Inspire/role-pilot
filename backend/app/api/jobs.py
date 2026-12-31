"""Remote Jobs API (§B.9). Every endpoint validates auth, ownership, state and policy."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Header, Query
from sqlalchemy import func, select

from app.applications import policy as app_policy
from app.core import audit
from app.core.config import get_settings
from app.core.deps import DB, CurrentUser, get_owned
from app.jobs import scheduler, service
from app.models.applications import Application
from app.models.jobs import JobListing, JobListingSource, JobMatch, JobSearchRun, JobSource, SavedSearch
from app.schemas.common import Message
from app.schemas.jobs import (
    ApplicationOut,
    DismissIn,
    JobDetailOut,
    JobFeedbackIn,
    JobListingOut,
    JobListOut,
    JobMatchOut,
    JobPreferencesIn,
    JobPreferencesOut,
    JobSourceOut,
    JobsPauseIn,
    JobSummaryOut,
    LinkHistoryOut,
    LinkImportIn,
    LinkImportOut,
    LinkPreviewIn,
    LinkPreviewOut,
    ManualJobIn,
    PrepareIn,
    SavedSearchIn,
    SavedSearchOut,
    SearchRunIn,
    SearchRunOut,
    SourceEnableIn,
    SourcePauseIn,
    TermsReviewIn,
)

router = APIRouter(tags=["jobs"])


def _prefs_out(prefs: Any) -> JobPreferencesOut:
    out = JobPreferencesOut.model_validate(prefs)
    out.next_runs = scheduler.next_runs(prefs) if prefs.schedule_enabled and not prefs.discovery_paused else []
    return out


@router.get("/jobs/preferences", response_model=JobPreferencesOut)
def get_prefs(db: DB, user: CurrentUser) -> JobPreferencesOut:
    return _prefs_out(service.get_preferences(db, user))


@router.put("/jobs/preferences", response_model=JobPreferencesOut)
def put_prefs(body: JobPreferencesIn, db: DB, user: CurrentUser) -> JobPreferencesOut:
    return _prefs_out(service.update_preferences(db, user, body.model_dump(exclude_unset=True)))


@router.post("/jobs/preferences/refresh-skills", response_model=JobPreferencesOut)
def refresh_skills(db: DB, user: CurrentUser) -> JobPreferencesOut:
    """Rebuild job skills from approved profile claims, default CV and user edits (JOB-001)."""
    return _prefs_out(service.refresh_skills(db, user))


@router.post("/jobs/search-runs", status_code=202)
def trigger_search(db: DB, user: CurrentUser, body: SearchRunIn | None = None) -> dict[str, Any]:
    return service.run_now(db, user, body.terms if body else None)


@router.get("/jobs/search-runs", response_model=list[SearchRunOut])
def list_runs(db: DB, user: CurrentUser, limit: int = Query(default=50, le=200)) -> list[JobSearchRun]:
    return list(db.scalars(select(JobSearchRun).where(JobSearchRun.user_id == user.id)
                           .order_by(JobSearchRun.created_at.desc()).limit(limit)))


@router.get("/jobs/sources", response_model=list[JobSourceOut])
def list_sources(db: DB, user: CurrentUser) -> list[JobSource]:
    return service.ensure_sources(db)


@router.post("/jobs/sources/{source_id}/terms-review", response_model=JobSourceOut)
def terms_review(source_id: uuid.UUID, body: TermsReviewIn, db: DB, user: CurrentUser) -> JobSource:
    from app.core.deps import require_admin

    require_admin(user)
    src = db.get(JobSource, source_id)
    if src is None:
        from app.core.errors import NotFoundError

        raise NotFoundError("Source not found")
    return service.record_terms_review(db, user, src, body.status, body.notes)


@router.post("/jobs/sources/{source_id}/enable", response_model=JobSourceOut)
def enable_source(source_id: uuid.UUID, body: SourceEnableIn, db: DB, user: CurrentUser) -> JobSource:
    from app.core.deps import require_admin
    from app.core.errors import NotFoundError

    require_admin(user)
    src = db.get(JobSource, source_id)
    if src is None:
        raise NotFoundError("Source not found")
    return service.set_source_enabled(db, user, src, body.enabled)


@router.post("/jobs/sources/{source_id}/pause", response_model=JobSourceOut)
def pause_source(source_id: uuid.UUID, db: DB, user: CurrentUser, body: SourcePauseIn | None = None) -> JobSource:
    from app.core.errors import NotFoundError

    src = db.get(JobSource, source_id)
    if src is None:
        raise NotFoundError("Source not found")
    return service.set_source_paused(db, user, src, body.paused if body else True)


@router.post("/jobs/pause")
def pause_jobs(body: JobsPauseIn, db: DB, user: CurrentUser) -> dict[str, Any]:
    return service.pause(db, user, body.scope, body.paused)


@router.get("/jobs/metrics")
def job_metrics(db: DB, user: CurrentUser) -> dict[str, Any]:
    runs = db.scalars(select(JobSearchRun).where(JobSearchRun.user_id == user.id)
                      .order_by(JobSearchRun.created_at.desc()).limit(200)).all()
    durations = [(r.completed_at - r.started_at).total_seconds() for r in runs if r.completed_at and r.started_at]
    matches = db.scalars(select(JobMatch).where(JobMatch.user_id == user.id)).all()
    from collections import Counter

    return {
        "runs": {"total": len(runs), "by_status": dict(Counter(r.status for r in runs)),
                 "avg_duration_seconds": round(sum(durations) / len(durations), 2) if durations else None},
        "matches": {"total": len(matches), "excluded": sum(1 for m in matches if m.hard_excluded),
                    "by_status": dict(Counter(m.status for m in matches)),
                    "feedback": dict(Counter(m.feedback for m in matches if m.feedback)),
                    "avg_score": round(sum(m.score for m in matches if not m.hard_excluded) /
                                       max(1, sum(1 for m in matches if not m.hard_excluded)), 1)},
        "sources": [{"key": s.provider_key, "health": s.health_status, "enabled": s.enabled, "paused": s.paused,
                     "last_success_at": s.last_success_at, "last_error_code": s.last_error_code}
                    for s in db.scalars(select(JobSource))],
    }


@router.get("/jobs/insights")
def insights(db: DB, user: CurrentUser) -> dict[str, Any]:
    return service.market_insights(db, user)


@router.get("/jobs/saved-searches", response_model=list[SavedSearchOut])
def list_saved(db: DB, user: CurrentUser) -> list[SavedSearch]:
    return list(db.scalars(select(SavedSearch).where(SavedSearch.user_id == user.id)))


@router.post("/jobs/saved-searches", response_model=SavedSearchOut, status_code=201)
def create_saved(body: SavedSearchIn, db: DB, user: CurrentUser) -> SavedSearch:
    ss = SavedSearch(user_id=user.id, **body.model_dump())
    db.add(ss)
    db.commit()
    return ss


@router.delete("/jobs/saved-searches/{search_id}", response_model=Message)
def delete_saved(search_id: uuid.UUID, db: DB, user: CurrentUser) -> Message:
    db.delete(get_owned(db, SavedSearch, search_id, user))
    db.commit()
    return Message(message="Deleted")


@router.post("/jobs/manual", response_model=JobSummaryOut, status_code=201)
def manual_import(body: ManualJobIn, db: DB, user: CurrentUser) -> JobSummaryOut:
    """Fallback for sources without programmatic access: paste a URL (and optionally the text)."""
    from app.core import ratelimit

    ratelimit.check(f"manual_job:{user.id}", 20, 3600)
    m = service.import_manual_listing(db, user, body.url, body.text, body.title, body.employer)
    listing = db.get(JobListing, m.job_listing_id)
    return JobSummaryOut(listing=JobListingOut.model_validate(listing), match=JobMatchOut.model_validate(m),
                         is_new=True)


# Test seam: lets tests serve pages without the network (same idea as connector transports).
link_fetch_options: dict[str, Any] = {}


def _link_import_enabled(url: str, user_id: uuid.UUID, *, fetch_limit: int) -> None:
    from app.core import ratelimit
    from app.core.errors import NotFoundError
    from app.jobs.normalization import domain_of

    if not get_settings().link_import_v2_enabled:
        raise NotFoundError("Apply from link is not enabled on this server")
    ratelimit.check(f"link_import:{user_id}", fetch_limit, 3600)
    ratelimit.check(f"link_fetch_domain:{domain_of(url)}", 30, 60)  # be polite to any one site


@router.post("/jobs/import-link/preview", response_model=LinkPreviewOut)
def link_preview(body: LinkPreviewIn, db: DB, user: CurrentUser) -> dict[str, Any]:
    """Read a pasted job link (or pasted text) and show what was found, for review. Drafts nothing (LINK-004)."""
    from app.jobs import link_import

    _link_import_enabled(body.url, user.id, fetch_limit=30)
    return link_import.preview(db, user, body.url, body.text, **link_fetch_options)


@router.post("/jobs/import-link", response_model=LinkImportOut, status_code=201)
def link_import_create(body: LinkImportIn, db: DB, user: CurrentUser,
                       idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")) -> Any:
    """Add the reviewed job and (by default) draft the CV and cover letter. NEVER submits (JOB-012)."""
    from fastapi.encoders import jsonable_encoder
    from fastapi.responses import JSONResponse

    from app.core import idempotency
    from app.jobs import link_import

    endpoint = "import_link"
    payload = body.model_dump(mode="json")
    rec = idempotency.lookup(db, user.id, idempotency_key, endpoint, payload)
    if rec:
        return JSONResponse(rec.response_body, status_code=rec.response_status)
    _link_import_enabled(body.url, user.id, fetch_limit=20)
    result = link_import.import_link(db, user, body.url, body.text,
                                     body.overrides.model_dump() if body.overrides else None, prepare=body.prepare,
                                     acknowledge_risk=body.acknowledge_risk, **link_fetch_options)
    idempotency.store(db, user.id, idempotency_key, endpoint, payload, 201, jsonable_encoder(result))
    db.commit()
    return result


@router.get("/jobs/import-link/history", response_model=list[LinkHistoryOut])
def link_history(db: DB, user: CurrentUser) -> list[dict[str, Any]]:
    from app.jobs import link_import

    if not get_settings().link_import_v2_enabled:
        return []
    return link_import.history(db, user)


@router.get("/jobs", response_model=JobListOut)
def list_jobs(db: DB, user: CurrentUser, status: str | None = None, include_excluded: bool = False,
              min_score: float | None = None, eligibility: str | None = None, q: str | None = None,
              sort: str = Query(default="score", pattern="^(score|posted|first_seen)$"),
              page: int = Query(default=1, ge=1), page_size: int = Query(default=25, ge=1, le=100)) -> JobListOut:
    stmt = select(JobMatch, JobListing).join(JobListing, JobListing.id == JobMatch.job_listing_id) \
        .where(JobMatch.user_id == user.id)
    if not include_excluded:
        stmt = stmt.where(JobMatch.hard_excluded.is_(False))
    if get_settings().environment != "test":
        # Sample listings point at reserved *.example domains that never resolve; keep them out of real results.
        stmt = stmt.where(~JobListing.canonical_url.like("%.example/%"))
    if status:
        stmt = stmt.where(JobMatch.status == status)
    else:
        stmt = stmt.where(JobMatch.status != "dismissed")
    if min_score is not None:
        stmt = stmt.where(JobMatch.score >= min_score)
    if eligibility:
        stmt = stmt.where(JobListing.eligibility_status == eligibility)
    if q:
        like = q.lower()[:100]
        stmt = stmt.where(func.lower(JobListing.title).contains(like) | func.lower(JobListing.employer_name).contains(like))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    order = {"score": (JobMatch.score.desc(), JobListing.posted_at.desc(), JobListing.ref_number),
             "posted": (JobListing.posted_at.desc(), JobListing.ref_number),
             "first_seen": (JobListing.first_seen_at.desc(), JobListing.ref_number)}[sort]
    rows = db.execute(stmt.order_by(*order).offset((page - 1) * page_size).limit(page_size)).all()
    apps = {a.job_listing_id: a.state for a in db.scalars(select(Application).where(Application.user_id == user.id))}
    items = [JobSummaryOut(listing=JobListingOut.model_validate(li), match=JobMatchOut.model_validate(m),
                           is_new=m.status == "new", application_state=apps.get(li.id)) for m, li in rows]
    return JobListOut(items=items, total=total, page=page, page_size=page_size)


@router.get("/jobs/{job_id}", response_model=JobDetailOut)
def job_detail(job_id: uuid.UUID, db: DB, user: CurrentUser) -> JobDetailOut:
    listing, m = service.get_listing_for_user(db, user, job_id)
    if m.status == "new":
        m.status = "seen"
        db.commit()
    provenance = db.scalars(select(JobListingSource).where(JobListingSource.job_listing_id == listing.id)).all()
    app = db.scalar(select(Application).where(Application.user_id == user.id, Application.job_listing_id == listing.id))
    return JobDetailOut(listing=JobListingOut.model_validate(listing), match=JobMatchOut.model_validate(m),
                        is_new=False, application_state=app.state if app else None,
                        description_text=listing.description_text,
                        requirements_required=listing.requirements_required,
                        requirements_preferred=listing.requirements_preferred, provenance=provenance,
                        application_id=app.id if app else None)


@router.post("/jobs/{job_id}/save", response_model=JobMatchOut)
def save(job_id: uuid.UUID, db: DB, user: CurrentUser) -> JobMatch:
    return service.save_job(db, user, job_id)


@router.post("/jobs/{job_id}/dismiss", response_model=JobMatchOut)
def dismiss(job_id: uuid.UUID, db: DB, user: CurrentUser, body: DismissIn | None = None) -> JobMatch:
    return service.dismiss_job(db, user, job_id, body.reason if body else None)


@router.post("/jobs/{job_id}/feedback")
def feedback(job_id: uuid.UUID, body: JobFeedbackIn, db: DB, user: CurrentUser) -> dict[str, Any]:
    return service.job_feedback(db, user, job_id, body.label, body.reason)


@router.post("/jobs/{job_id}/prepare-application", response_model=ApplicationOut, status_code=201)
def prepare(job_id: uuid.UUID, db: DB, user: CurrentUser, body: PrepareIn | None = None,
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")) -> Application:
    """Build a draft package for review. This endpoint NEVER submits anything."""
    listing, _ = service.get_listing_for_user(db, user, job_id)
    app = app_policy.prepare(db, user, listing, resume_asset_id=body.resume_asset_id if body else None,
                             acknowledge_risk=body.acknowledge_risk if body else False)
    audit.record(db, user_id=user.id, event_type="jobs.prepare_requested", resource_type="job_listing",
                 resource_id=listing.id, metadata={"idempotency_key": bool(idempotency_key)})
    db.commit()
    return app
