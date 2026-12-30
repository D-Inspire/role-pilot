"""Apply from a pasted link (PRD v1.2 LINK-001…010): read the job, let the user check it, then draft the application.

Nothing here submits anything — "Draft my application" ends at ``ready_for_review`` like every other prepare
(JOB-012). Pages are fetched SSRF-safely, never past a login wall, and their content is untrusted data.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import audit
from app.core.errors import ValidationFailed
from app.core.text import sanitize_untrusted, strip_html
from app.jobs.extract import ExtractedJob, ats, jsonld, llm, page
from app.jobs.normalization import canonical_url, domain_of, finalize
from app.jobs.safe_fetch import UnsafeURL, safe_get, validate_url
from app.jobs.sources.base import NormalizedJob
from app.jobs.verification import verify
from app.models.applications import Application
from app.models.jobs import JobListing, LinkImport
from app.models.user import User

# Sites whose job pages need a signed-in session or whose terms forbid automated reading: ask for the text instead.
LOGIN_WALL = ("linkedin.com", "indeed.com", "glassdoor.com", "facebook.com", "x.com", "twitter.com",
              "instagram.com")
MIN_TEXT_CHARS = 300
OVERRIDABLE = {"title": 500, "employer": 255, "location_text": 500, "employment_type": 40, "compensation_text": 255}


@dataclass
class ReadResult:
    job: ExtractedJob | None
    reason: str | None = None  # login_required | fetch_failed | too_little_text
    message: str = ""


def _behind_login(url: str) -> bool:
    host = domain_of(url) or ""
    return any(host == d or host.endswith("." + d) for d in LOGIN_WALL)


def _from_pasted(url: str, text: str) -> ExtractedJob:
    body = strip_html(text)
    first = next((ln.strip() for ln in body.splitlines() if ln.strip()), "")
    title = first if 0 < len(first) <= 150 else "Untitled listing"
    return ExtractedJob(url=url, title=title, employer=page.employer_from_domain(url), description_text=body,
                        method="pasted_text", apply_url=url,
                        field_sources={"title": "first_line" if title != "Untitled listing" else "missing",
                                       "employer": "domain", "description_text": "pasted_text"})


def read_link(db: Session, user: User, url: str, text: str | None, *, transport: httpx.BaseTransport | None = None,
              resolve: bool = True) -> ReadResult:
    """Extract a job from the pasted text, or else from the page. ``UnsafeURL`` propagates (a hard 422)."""
    url = validate_url(url, resolve=resolve)
    if text and text.strip():
        refined = llm.refine(db, user.id, _from_pasted(url, text))
        return ReadResult(replace(refined, method="pasted_text"))
    if _behind_login(url):
        return ReadResult(None, "login_required", f"{domain_of(url)} only shows jobs to signed-in users, so RolePilot "
                          "doesn't read it. Open the job, copy its full text and paste it here.")

    def fetch(u: str) -> str:
        return safe_get(u, transport=transport, resolve=resolve)[2]

    job: ExtractedJob | None
    try:
        job = ats.extract(url, fetch)
    except (ValidationFailed, httpx.HTTPError):
        job = None  # closed posting or API hiccup — fall back to the page itself
    if job is None:
        try:
            final, _ctype, body = safe_get(url, transport=transport, resolve=resolve)
        except UnsafeURL:
            raise
        except ValidationFailed as exc:
            return ReadResult(None, "fetch_failed", f"Couldn't read that page ({exc.message}). Paste the job text here.")
        except httpx.HTTPError:
            return ReadResult(None, "fetch_failed", "Couldn't reach that page. Check the link, or paste the job text.")
        job = jsonld.extract(body, final) or page.extract(body, final)
        if job.method == "html":
            job = llm.refine(db, user.id, job)
    if len(job.description_text) < MIN_TEXT_CHARS:
        return ReadResult(None, "too_little_text", "That page didn't include the job description (it may load it "
                          "with JavaScript). Copy the job text from your browser and paste it here.")
    return ReadResult(job)


def _apply_overrides(job: ExtractedJob, overrides: dict[str, Any] | None) -> ExtractedJob:
    for key, limit in OVERRIDABLE.items():
        v = (overrides or {}).get(key)
        if isinstance(v, str) and v.strip():
            setattr(job, key, sanitize_untrusted(strip_html(v), limit))
            job.field_sources[key] = "you"
    return job


def to_normalized(job: ExtractedJob) -> NormalizedJob:
    return NormalizedJob(
        external_id=job.external_id, source_url=job.url, apply_url=job.apply_url or job.url,
        employer_name=job.employer, title=job.title, description_text=job.description_text,
        employer_domain=job.employer_domain, location_text=job.location_text, eligibility_text=job.location_text,
        employment_type=job.employment_type, compensation_text=job.compensation_text, posted_at=job.posted_at,
        deadline_at=job.deadline_at, remote_hint=job.remote_hint, excerpt=job.description_text[:400],
        metadata={"manual": True, "link_import": job.method})


def _existing(db: Session, user: User, *urls: str) -> tuple[JobListing, Application | None] | None:
    for u in dict.fromkeys(canonical_url(x) for x in urls if x):
        listing = db.scalar(select(JobListing).where(JobListing.canonical_url == u))
        if listing is not None:
            app = db.scalar(select(Application).where(Application.user_id == user.id,
                                                      Application.job_listing_id == listing.id))
            return listing, app
    return None


def _existing_out(found: tuple[JobListing, Application | None] | None) -> dict[str, Any] | None:
    if found is None:
        return None
    listing, app = found
    return {"job_id": listing.id, "ref_number": listing.ref_number, "application_id": app.id if app else None,
            "application_state": app.state if app else None}


def _record(db: Session, user: User, url: str, status: str, *, listing: JobListing | None = None,
            app: Application | None = None, error: str | None = None) -> LinkImport:
    canon = canonical_url(url)
    rec = db.scalar(select(LinkImport).where(LinkImport.user_id == user.id, LinkImport.canonical_url == canon)
                    .order_by(LinkImport.created_at.desc()).limit(1))
    if rec is None:
        rec = LinkImport(user_id=user.id, url=url[:2048], canonical_url=canon[:2048], status=status)
        db.add(rec)
    rec.status, rec.error_code = status, error
    rec.job_listing_id = listing.id if listing else rec.job_listing_id
    rec.application_id = app.id if app else rec.application_id
    return rec


def _needs_text(url: str, r: ReadResult) -> dict[str, Any]:
    return {"status": "needs_text", "reason": r.reason, "message": r.message, "url": url,
            "canonical_url": canonical_url(url)}


def preview(db: Session, user: User, url: str, text: str | None, **fetch_opts: Any) -> dict[str, Any]:
    """What RolePilot read from the link, for the user to check. Saves nothing but the history entry."""
    url = validate_url(url, resolve=fetch_opts.get("resolve", True))
    found = _existing(db, user, url)
    if found is not None and not (text and text.strip()):
        listing = found[0]
        return {"status": "ready", "reason": None, "message": "You've already added this job; it will be reused.",
                "url": url, "canonical_url": listing.canonical_url, "extraction_method": listing.extraction_method,
                "fields": {"title": listing.title, "employer": listing.employer_name,
                           "location_text": listing.location_text, "employment_type": listing.employment_type,
                           "compensation_text": listing.compensation_text, "apply_url": listing.apply_url,
                           "description_excerpt": listing.description_text[:1500],
                           "description_chars": len(listing.description_text)},
                "field_sources": {}, "requirements_required": listing.requirements_required,
                "requirements_preferred": listing.requirements_preferred,
                "skills_required": listing.skills_required, "remote_status": listing.remote_status,
                "eligibility_status": listing.eligibility_status, "eligibility_text": listing.eligibility_text,
                "risk_level": listing.risk_level, "risk_flags": listing.risk_flags,
                "injection_suspected": listing.injection_suspected, "existing": _existing_out(found)}
    r = read_link(db, user, url, text, **fetch_opts)
    if r.job is None:
        _record(db, user, url, "needs_text", error=r.reason)
        db.commit()
        return _needs_text(url, r)
    job = r.job
    fj = finalize(to_normalized(job))
    v = verify(fj, datetime.now(UTC))
    return {"status": "ready", "reason": None, "message": None, "url": url, "canonical_url": fj.canonical_url,
            "extraction_method": job.method,
            "fields": {"title": job.title, "employer": job.employer, "location_text": job.location_text,
                       "employment_type": job.employment_type, "compensation_text": job.compensation_text,
                       "apply_url": job.apply_url, "description_excerpt": fj.description_text[:1500],
                       "description_chars": len(fj.description_text)},
            "field_sources": job.field_sources, "requirements_required": fj.requirements_required,
            "requirements_preferred": fj.requirements_preferred, "skills_required": fj.skills_required,
            "remote_status": fj.remote_status, "eligibility_status": fj.eligibility.status,
            "eligibility_text": fj.eligibility.text, "risk_level": v.risk_level, "risk_flags": v.risk_flags,
            "injection_suspected": fj.injection_suspected, "existing": _existing_out(_existing(db, user, job.url))}


def import_link(db: Session, user: User, url: str, text: str | None, overrides: dict[str, Any] | None, *,
                prepare: bool, acknowledge_risk: bool = False, **fetch_opts: Any) -> dict[str, Any]:
    """Create (or reuse) the listing and match, then optionally draft the application. Never submits."""
    from app.applications import policy as app_policy
    from app.jobs.service import ensure_sources, get_preferences, upsert_listing, upsert_match

    url = validate_url(url, resolve=fetch_opts.get("resolve", True))
    found = _existing(db, user, url)
    reused, method = found is not None, None
    if found is None:
        r = read_link(db, user, url, text, **fetch_opts)
        if r.job is None:
            _record(db, user, url, "needs_text", error=r.reason)
            db.commit()
            raise ValidationFailed(r.message, code="needs_text", details={"reason": r.reason})
        found = _existing(db, user, r.job.url)
        if found is None:
            job = _apply_overrides(r.job, overrides)
            src = next((s for s in ensure_sources(db) if s.provider_key == "manual"), None)
            listing, created = upsert_listing(db, to_normalized(job), src)
            reused = not created
            if created:
                listing.extraction_method = method = job.method
        else:
            reused = True
    if found is not None:
        listing = found[0]
    upsert_match(db, user, get_preferences(db, user), listing)
    rec = _record(db, user, url, "imported", listing=listing)
    audit.record(db, user_id=user.id, event_type="jobs.link_import", resource_type="job_listing",
                 resource_id=listing.id, metadata={"domain": domain_of(url), "method": method, "reused": reused})
    db.commit()
    app = db.scalar(select(Application).where(Application.user_id == user.id,
                                              Application.job_listing_id == listing.id))
    drafted = False
    # Re-pasting a link must never rebuild a package the user may already have edited or confirmed.
    if prepare and (app is None or app.state in ("discovered", "shortlisted")):
        is_new_app = app is None
        app = app_policy.prepare(db, user, listing, acknowledge_risk=acknowledge_risk)
        if is_new_app:
            app.origin = "pasted_link"
        drafted = True
    if app is not None and prepare:
        _record(db, user, url, "prepared", listing=listing, app=app)
        db.commit()
    return {"job_id": listing.id, "ref_number": listing.ref_number, "application_id": app.id if app else None,
            "application_state": app.state if app else None, "reused": reused,
            "overrides_applied": not reused and bool(overrides),
            "message": ("Drafting your CV and cover letter for this job. Nothing will be sent until you confirm."
                        if drafted else "You already have an application for this job; it was left as it is."
                        if prepare else "Job added. Draft the application whenever you're ready.")
            + (" This job was already in RolePilot, so its saved details were reused." if reused else ""),
            "import_id": rec.id}


def history(db: Session, user: User, limit: int = 50) -> list[dict[str, Any]]:
    rows = db.scalars(select(LinkImport).where(LinkImport.user_id == user.id)
                      .order_by(LinkImport.updated_at.desc()).limit(limit)).all()
    out = []
    for rec in rows:
        listing = db.get(JobListing, rec.job_listing_id) if rec.job_listing_id else None
        app = db.get(Application, rec.application_id) if rec.application_id else None
        out.append({"id": rec.id, "url": rec.url, "status": rec.status, "error_code": rec.error_code,
                    "job_id": rec.job_listing_id, "title": listing.title if listing else None,
                    "employer": listing.employer_name if listing else None, "application_id": rec.application_id,
                    "application_state": app.state if app else None, "updated_at": rec.updated_at})
    return out

