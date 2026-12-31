"""Jobs module services: preferences, skills profile, source registry, discovery runs, matches."""

from __future__ import annotations

import logging
import re
import time
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import audit
from app.core.config import get_settings
from app.core.errors import NotFoundError, PolicyViolation, RateLimited, ValidationFailed
from app.core.logging import log_event
from app.core.taxonomy import ROLE_FAMILIES, find_skills
from app.jobs import scoring
from app.jobs.deduplication import find_duplicate, next_ref_number
from app.jobs.normalization import REGION_ALIASES, FinalJob, finalize
from app.jobs.sources.base import NormalizedJob, SearchQuery, SourceError
from app.jobs.sources.connectors import CONNECTORS, ManualURLConnector, connector_for
from app.jobs.verification import verify
from app.knowledge.profile_service import approved_claims
from app.models.applications import ApplicationAsset
from app.models.jobs import (
    JobListing,
    JobListingSource,
    JobMatch,
    JobSearchPreferences,
    JobSearchRun,
    JobSource,
    JobSourceCheckpoint,
    SavedSearch,
)
from app.models.user import User
from app.notifications.service import notify

logger = logging.getLogger(__name__)
WORK_TYPES = {"full_time", "part_time", "contract", "internship"}
SENIORITIES = {"intern", "junior", "mid", "senior", "lead"}
HHMM = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


# ---------------------------------------------------------------- preferences ------------------
def get_preferences(db: Session, user: User) -> JobSearchPreferences:
    prefs = db.scalar(select(JobSearchPreferences).where(JobSearchPreferences.user_id == user.id))
    if prefs is None:
        prefs = JobSearchPreferences(user_id=user.id, timezone=user.timezone or "UTC")
        db.add(prefs)
        db.flush()
        prefs.job_skills = build_job_skills(db, user, prefs)
        db.commit()
    return prefs


def update_preferences(db: Session, user: User, data: dict[str, Any]) -> JobSearchPreferences:
    prefs = get_preferences(db, user)
    hard_before = _hard_constraints(prefs)
    if "timezone" in data:
        try:
            ZoneInfo(data["timezone"])
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValidationFailed("Unknown timezone") from exc
    if "run_times" in data:
        times = data["run_times"]
        if not isinstance(times, list) or not 1 <= len(times) <= 4 or not all(HHMM.match(t) for t in times):
            raise ValidationFailed("run_times must be 1–4 times formatted HH:MM (default twice daily)")
        data["run_times"] = sorted(set(times))
    if "work_types" in data and not set(data["work_types"]) <= WORK_TYPES:
        raise ValidationFailed(f"work_types must be within {sorted(WORK_TYPES)}")
    if "seniority" in data and not set(data["seniority"]) <= SENIORITIES:
        raise ValidationFailed(f"seniority must be within {sorted(SENIORITIES)}")
    if "role_families" in data and not set(data["role_families"]) <= set(ROLE_FAMILIES):
        raise ValidationFailed(f"role_families must be within {sorted(ROLE_FAMILIES)}")
    if "eligible_regions" in data and not set(data["eligible_regions"]) <= set(REGION_ALIASES):
        raise ValidationFailed(f"eligible_regions must be within {sorted(REGION_ALIASES)}")
    if data.get("salary_currency") and not re.fullmatch(r"[A-Z]{3}", data["salary_currency"]):
        raise ValidationFailed("salary_currency must be a 3-letter ISO code")
    if data.get("salary_floor") is not None and data["salary_floor"] < 0:
        raise ValidationFailed("salary_floor must be positive")
    if "score_weights" in data:
        scoring.validate_weights(data["score_weights"])
    if "job_skills" in data:
        data["job_skills"] = [{"skill": str(s["skill"])[:80], "source": "user", "confidence": 0.8,
                               "evidence": [{"signal": "user_provided"}]}
                              for s in data["job_skills"] if isinstance(s, dict) and s.get("skill")]
        data["job_skills"] = [s for s in prefs.job_skills or [] if s.get("source") != "user"] + data["job_skills"]
    for key, value in data.items():
        if hasattr(prefs, key) and key not in ("id", "user_id", "created_at", "learned_adjustments"):
            setattr(prefs, key, value)
    changed = _hard_constraints(prefs) != hard_before
    audit.record(db, user_id=user.id, event_type="jobs.preferences_updated", resource_type="job_search_preferences",
                 resource_id=prefs.id, metadata={"fields": sorted(data.keys()), "hard_constraints_changed": changed})
    db.commit()
    if changed:
        rescore_all(db, user)
    return prefs


def _hard_constraints(p: JobSearchPreferences) -> tuple[Any, ...]:
    return (tuple(p.exclude_terms or []), tuple(p.blocked_employers or []), tuple(p.work_types or []),
            p.user_country, tuple(p.eligible_regions or []))


def build_job_skills(db: Session, user: User, prefs: JobSearchPreferences) -> list[dict[str, Any]]:
    """JOB-001: skills from approved profile claims + verified CV + user edits, with evidence."""
    out: dict[str, dict[str, Any]] = {}
    for c in approved_claims(db, user):
        kind = "interest" if c.claim_type == "emerging_interest" else "profile"
        prev = out.get(c.subject)
        if prev and prev["source"] == "profile":
            continue
        out[c.subject] = {"skill": c.subject, "source": kind, "claim_type": c.claim_type,
                          "confidence": c.confidence, "claim_id": str(c.id),
                          "evidence": [{"claim_id": str(c.id), "signal": c.claim_type}]}
    resume = db.scalar(select(ApplicationAsset).where(ApplicationAsset.user_id == user.id,
                                                      ApplicationAsset.asset_type == "resume",
                                                      ApplicationAsset.deleted_at.is_(None),
                                                      ApplicationAsset.is_default_resume.is_(True)))
    if resume:
        from app.applications.assets import read_asset_text

        text = read_asset_text(resume)
        for skill in find_skills(text):
            if skill not in out or out[skill]["source"] == "interest":
                out[skill] = {"skill": skill, "source": "cv", "confidence": 0.75, "asset_id": str(resume.id),
                              "evidence": [{"asset_id": str(resume.id), "signal": "listed_in_cv"}]}
    for s in prefs.job_skills or []:
        if s.get("source") == "user":
            out[s["skill"]] = s
    return sorted(out.values(), key=lambda s: (-float(s.get("confidence", 0)), s["skill"]))


def matching_skills(prefs: JobSearchPreferences) -> set[str]:
    return {s["skill"] for s in prefs.job_skills or [] if s.get("source") in ("profile", "cv", "user")}


def refresh_skills(db: Session, user: User) -> JobSearchPreferences:
    prefs = get_preferences(db, user)
    prefs.job_skills = build_job_skills(db, user, prefs)
    db.commit()
    rescore_all(db, user)
    return prefs


# ---------------------------------------------------------------- source registry --------------
def ensure_sources(db: Session) -> list[JobSource]:
    s = get_settings()
    configs = {"greenhouse": {"boards": s.greenhouse_boards}, "lever": {"companies": s.lever_companies},
               "rss": {"feeds": s.job_rss_feeds}}
    existing = {src.provider_key: src for src in db.scalars(select(JobSource)).all()}
    for key, cls in CONNECTORS.items():
        conn = cls()
        src = existing.get(key)
        if src is None:
            src = JobSource(provider_key=key, display_name=cls.display_name, connector_type=cls.connector_type,
                            capabilities_json=conn.capabilities(), terms_url=cls.terms_url,
                            rate_limit_policy=dict(cls.rate_limit_policy), config_json=configs.get(key, {}),
                            authorization_status="not_required" if cls.connector_type != "unverified_platform"
                            else "not_available")
            if key in ("fixture", "manual") and not s.is_production:
                # Internal sample data / user-pasted URLs involve no third-party terms.
                src.terms_review_status = "approved"
                src.terms_review_notes = "Internal source; no third-party terms apply"
                src.terms_reviewed_at = datetime.now(UTC)
                # Sample listings use unreachable *.example links, so they only run in automated tests.
                src.enabled = key == "manual" or s.environment == "test"
            db.add(src)
        else:
            src.capabilities_json = conn.capabilities()
            if key == "fixture" and src.enabled and s.environment != "test":
                src.enabled = False  # retire sample data that older versions enabled in development
            if key in configs:
                src.config_json = {**(src.config_json or {}), **{k: v for k, v in configs[key].items() if v}}
    db.commit()
    return list(db.scalars(select(JobSource).order_by(JobSource.provider_key)).all())


def record_terms_review(db: Session, user: User, src: JobSource, status: str, notes: str) -> JobSource:
    if status not in ("approved", "rejected", "pending"):
        raise ValidationFailed("status must be approved, rejected or pending")
    if src.connector_type == "unverified_platform" and status == "approved":
        raise PolicyViolation("No authorized API access is confirmed for this platform; it cannot be approved",
                              code="no_authorized_access")
    src.terms_review_status = status
    src.terms_review_notes = notes[:4000]
    src.terms_reviewed_at = datetime.now(UTC)
    if status != "approved":
        src.enabled = False
    audit.record(db, user_id=user.id, event_type="jobs.source_terms_reviewed", resource_type="job_source",
                 resource_id=src.id, metadata={"status": status})
    db.commit()
    return src


def set_source_enabled(db: Session, user: User, src: JobSource, enabled: bool) -> JobSource:
    if enabled and src.terms_review_status != "approved":
        raise PolicyViolation("Sources stay disabled until their terms/authorization review is approved",
                              code="terms_review_required")
    if enabled and not any(src.capabilities_json.get(k) for k in ("search", "detail")):
        raise PolicyViolation("This source has no supported discovery capability", code="capability_unsupported")
    src.enabled = enabled
    audit.record(db, user_id=user.id, event_type="jobs.source_enabled" if enabled else "jobs.source_disabled",
                 resource_type="job_source", resource_id=src.id)
    db.commit()
    return src


def set_source_paused(db: Session, user: User, src: JobSource, paused: bool) -> JobSource:
    src.paused = paused
    audit.record(db, user_id=user.id, event_type="jobs.source_paused" if paused else "jobs.source_resumed",
                 resource_type="job_source", resource_id=src.id)
    db.commit()
    return src


# ---------------------------------------------------------------- runs ----------------------------
def _queries(db: Session, user: User, prefs: JobSearchPreferences, override: list[str] | None) -> list[list[str]]:
    if override:
        return [override]
    base = list(prefs.include_terms or [])
    if not base:
        fams = prefs.role_families or []
        base = [ROLE_FAMILIES[f][0] for f in fams if f in ROLE_FAMILIES][:3]
    if not base:
        base = [s["skill"] for s in (prefs.job_skills or []) if s.get("source") in ("profile", "cv", "user")][:3]
    queries = [base or ["software engineer"]]
    for ss in db.scalars(select(SavedSearch).where(SavedSearch.user_id == user.id, SavedSearch.active.is_(True))):
        queries.append(ss.query.split(","))
    return queries


def create_run_group(db: Session, user: User, trigger: str, slot_key: str,
                     query_override: list[str] | None = None) -> tuple[uuid.UUID, list[JobSearchRun]]:
    prefs = get_preferences(db, user)
    if prefs.discovery_paused:
        raise PolicyViolation("Job discovery is paused", code="discovery_paused")
    sources = [s for s in ensure_sources(db) if s.enabled and not s.paused and s.capabilities_json.get("search")]
    group = uuid.uuid4()
    runs: list[JobSearchRun] = []
    for src in sources:
        run = JobSearchRun(user_id=user.id, source_id=src.id, run_group_id=group, trigger_type=trigger,
                           slot_key=slot_key, query_snapshot={"queries": _queries(db, user, prefs, query_override)})
        nested = db.begin_nested()
        try:
            db.add(run)
            db.flush()
            nested.commit()
            runs.append(run)
        except IntegrityError:
            nested.rollback()  # this slot already ran for this source → idempotent skip
    db.commit()
    return group, runs


def run_now(db: Session, user: User, query: list[str] | None = None, trigger: str = "manual") -> dict[str, Any]:
    s = get_settings()
    prefs = get_preferences(db, user)
    now = datetime.now(UTC)
    if prefs.last_manual_run_at and (now - prefs.last_manual_run_at).total_seconds() < s.job_manual_run_cooldown_seconds:
        raise RateLimited("A manual search ran recently; please wait a few minutes", code="manual_run_cooldown")
    prefs.last_manual_run_at = now
    group, runs = create_run_group(db, user, trigger, f"{trigger}:{uuid.uuid4().hex}", query)
    audit.record(db, user_id=user.id, event_type="jobs.search_triggered", resource_type="job_search_run",
                 resource_id=group, metadata={"trigger": trigger, "sources": len(runs)})
    db.commit()
    from app.workers.tasks import execute_job_search_group

    execute_job_search_group.delay(str(user.id), str(group))
    return {"run_group_id": str(group), "run_ids": [str(r.id) for r in runs], "sources": len(runs)}


def execute_run_group(db: Session, user_id: uuid.UUID, group_id: uuid.UUID, backoff_base: float = 2.0
                      ) -> dict[str, Any]:
    user = db.get(User, user_id)
    assert user is not None
    prefs = get_preferences(db, user)
    runs = db.scalars(select(JobSearchRun).where(JobSearchRun.run_group_id == group_id,
                                                 JobSearchRun.status == "pending")).all()
    totals = {"runs": len(runs), "results": 0, "new": 0, "failed_sources": 0}
    new_matches: list[JobMatch] = []
    for run in runs:
        if prefs.discovery_paused:  # kill switch re-checked per source
            run.status, run.error_summary = "skipped", "Discovery paused"
            db.commit()
            continue
        src = db.get(JobSource, run.source_id) if run.source_id else None
        if src is None or not src.enabled or src.paused:
            run.status, run.error_summary = "skipped", "Source disabled or paused"
            db.commit()
            continue
        min_interval = int((src.rate_limit_policy or {}).get("min_interval_seconds", 0))
        if min_interval and src.last_request_at and \
                (datetime.now(UTC) - src.last_request_at).total_seconds() < min_interval:
            run.status, run.error_summary = "skipped", "Respecting source rate-limit policy"
            db.commit()
            continue
        try:
            matches = _execute_source_run(db, user, prefs, run, src, backoff_base)
            new_matches.extend(matches)
            totals["results"] += run.result_count
            totals["new"] += run.new_count
        except SourceError as exc:  # isolated: other sources continue
            db.rollback()
            run = db.get(JobSearchRun, run.id)  # type: ignore[assignment]
            src = db.get(JobSource, src.id)  # type: ignore[assignment]
            assert run is not None and src is not None
            run.status, run.error_summary, run.completed_at = "failed", f"{exc.code}: {exc.message}", datetime.now(UTC)
            run.attempts = int(getattr(exc, "attempts", 1))
            src.health_status, src.last_error_code, src.last_error_at = "failing", exc.code, datetime.now(UTC)
            totals["failed_sources"] += 1
            notify(db, user.id, "source_failure", f"Job source '{src.display_name}' failed",
                   f"{exc.message}. Other sources were not affected.",
                   dedup_key=f"source_failure:{src.id}:{datetime.now(UTC):%Y-%m-%d}", resource_type="job_source",
                   resource_id=src.id, severity="warning", deep_link="/jobs/sources")
            db.commit()
    _notify_new_matches(db, user, prefs, new_matches)
    db.commit()
    return totals


def _execute_source_run(db: Session, user: User, prefs: JobSearchPreferences, run: JobSearchRun, src: JobSource,
                        backoff_base: float) -> list[JobMatch]:
    connector = connector_for(src.provider_key, src.config_json)
    cp = db.scalar(select(JobSourceCheckpoint).where(JobSourceCheckpoint.user_id == user.id,
                                                     JobSourceCheckpoint.source_id == src.id))
    if cp is None:
        cp = JobSourceCheckpoint(user_id=user.id, source_id=src.id)
        db.add(cp)
        db.flush()
    run.status, run.started_at, run.cursor_before = "running", datetime.now(UTC), cp.cursor
    db.commit()
    records: list[dict[str, Any]] = []
    cursor = cp.cursor
    for terms in run.query_snapshot.get("queries", [[]]):
        page = None
        for attempt in range(3):  # bounded retries with exponential backoff
            run.attempts = attempt + 1
            try:
                page = connector.search(SearchQuery(terms=terms), cursor)
                break
            except SourceError as exc:
                if not exc.retryable or attempt == 2:
                    exc.attempts = attempt + 1  # type: ignore[attr-defined]  # survives the rollback below
                    raise
                time.sleep(min(30.0, backoff_base ** attempt) if backoff_base else 0)
        assert page is not None
        records.extend(page.records)
        cursor = page.next_cursor
    src.last_request_at = datetime.now(UTC)
    matches: list[JobMatch] = []
    seen_listings: set[uuid.UUID] = set()
    for raw in records:
        try:
            nj = connector.normalize(raw)
        except Exception as exc:  # malformed record — skipped and logged, never fatal for the run
            log_event(logger, "job record skipped", logging.WARNING, source=src.provider_key, error=type(exc).__name__)
            continue
        listing, is_new = upsert_listing(db, nj, src)
        if listing.id in seen_listings:
            continue
        seen_listings.add(listing.id)
        run.result_count += 1
        if is_new:
            run.new_count += 1
        m = upsert_match(db, user, prefs, listing)
        if m is not None:
            matches.append(m)
    run.cursor_after = cursor
    cp.cursor, cp.last_success_at = cursor, datetime.now(UTC)
    run.status, run.completed_at = "completed", datetime.now(UTC)
    src.health_status, src.last_success_at, src.last_error_code = "healthy", datetime.now(UTC), None
    db.commit()
    return matches


def upsert_listing(db: Session, nj: NormalizedJob, src: JobSource | None) -> tuple[JobListing, bool]:
    fj = finalize(nj)
    now = datetime.now(UTC)
    existing, _match = find_duplicate(db, fj, src.id if src else None)
    if existing is not None:
        existing.last_seen_at = existing.last_checked_at = now
        sources = db.scalars(select(JobListingSource).where(JobListingSource.job_listing_id == existing.id)).all()
        if not any(s.source_url == nj.source_url and s.source_id == (src.id if src else None) for s in sources):
            db.add(JobListingSource(job_listing_id=existing.id, source_id=src.id if src else None,
                                    source_url=nj.source_url[:2048], external_id=nj.external_id,
                                    source_excerpt=nj.excerpt[:1000], source_metadata_json=nj.metadata))
        v = verify(fj, now, cross_source_count=len(sources) + 1)
        _apply_verification(existing, fj, v)
        db.flush()
        return existing, False
    v = verify(fj, now)
    listing = JobListing(
        ref_number=next_ref_number(db), canonical_url=fj.canonical_url[:2048], apply_url=fj.apply_url,
        application_domain=fj.application_domain, employer_name=nj.employer_name[:255],
        employer_domain=fj.employer_domain, title=nj.title[:500], description_text=fj.description_text,
        source_id=src.id if src else None, external_id=nj.external_id, remote_status=fj.remote_status,
        location_text=nj.location_text, eligibility_text=fj.eligibility.text,
        eligibility_status=fj.eligibility.status, eligible_regions=fj.eligibility.regions,
        employment_type=fj.employment_type, seniority=fj.seniority, compensation_min=fj.compensation.min,
        compensation_max=fj.compensation.max, compensation_currency=fj.compensation.currency,
        compensation_period=fj.compensation.period, compensation_text=fj.compensation.text,
        posted_at=fj.posted_at, deadline_at=fj.deadline_at, requirements_required=fj.requirements_required,
        requirements_preferred=fj.requirements_preferred, skills_required=fj.skills_required,
        skills_preferred=fj.skills_preferred, content_hash=fj.content_hash, fingerprint=fj.fingerprint,
        title_key=fj.title_key, injection_suspected=fj.injection_suspected)
    _apply_verification(listing, fj, v)
    from app.mail.recipients import best_candidate, find_candidates

    if contact := best_candidate(find_candidates(fj.description_text, fj.apply_url)):
        listing.contact_email, listing.contact_email_source = contact.email, contact.source
    db.add(listing)
    db.flush()
    db.add(JobListingSource(job_listing_id=listing.id, source_id=src.id if src else None,
                            source_url=nj.source_url[:2048], external_id=nj.external_id,
                            source_excerpt=nj.excerpt[:1000], source_metadata_json=nj.metadata))
    db.flush()
    return listing, True


def _apply_verification(listing: JobListing, fj: FinalJob, v: Any) -> None:
    if listing.listing_status not in ("closed",):
        listing.listing_status = v.listing_status
    listing.verification_status = v.verification_status
    listing.risk_level = v.risk_level
    listing.risk_flags = v.risk_flags


def upsert_match(db: Session, user: User, prefs: JobSearchPreferences, listing: JobListing) -> JobMatch | None:
    result = scoring.score_listing(listing, prefs, matching_skills(prefs))
    m = db.scalar(select(JobMatch).where(JobMatch.user_id == user.id, JobMatch.job_listing_id == listing.id))
    is_new = m is None
    if m is None:
        m = JobMatch(user_id=user.id, job_listing_id=listing.id, score_version=scoring.SCORE_VERSION)
        db.add(m)
    m.score, m.score_version, m.score_breakdown_json = result.score, scoring.SCORE_VERSION, result.breakdown
    m.matched_skills, m.adjacent_skills, m.missing_skills = result.matched_skills, result.adjacent_skills, \
        result.missing_skills
    m.eligibility_evidence_json, m.explanation = result.eligibility_evidence, result.explanation
    m.hard_excluded, m.exclusion_reasons = result.hard_excluded, result.exclusion_reasons
    db.flush()
    return m if is_new else None


def rescore_all(db: Session, user: User) -> int:
    prefs = get_preferences(db, user)
    n = 0
    for m in db.scalars(select(JobMatch).where(JobMatch.user_id == user.id)).all():
        listing = db.get(JobListing, m.job_listing_id)
        if listing:
            upsert_match(db, user, prefs, listing)
            n += 1
    db.commit()
    return n


def _notify_new_matches(db: Session, user: User, prefs: JobSearchPreferences, matches: list[JobMatch]) -> None:
    for m in matches:
        if m.hard_excluded or m.score < prefs.notify_min_score or m.notified_at:
            continue
        listing = db.get(JobListing, m.job_listing_id)
        assert listing is not None
        label = "unverified" if listing.verification_status == "unverified" else "new"
        n = notify(db, user.id, "job_match", f"New match J-{listing.ref_number}: {listing.title[:80]}",
                   f"{listing.employer_name} · fit score {m.score:.0f}", dedup_key=f"job_match:{listing.id}",
                   resource_type="job_listing", resource_id=listing.id, item_status=label,
                   deep_link=f"/jobs/{listing.id}")
        if n:
            m.notified_at = datetime.now(UTC)


# ---------------------------------------------------------------- manual import ------------------
def import_manual_listing(db: Session, user: User, url: str, text: str | None, title: str | None,
                          employer: str | None, resolve_dns: bool = True) -> JobMatch:
    src = next((s for s in ensure_sources(db) if s.provider_key == "manual"), None)
    connector = ManualURLConnector()
    raw = connector.fetch(url, text, title, employer, resolve=resolve_dns)
    listing, _ = upsert_listing(db, connector.normalize(raw), src)
    prefs = get_preferences(db, user)
    upsert_match(db, user, prefs, listing)
    audit.record(db, user_id=user.id, event_type="jobs.manual_import", resource_type="job_listing",
                 resource_id=listing.id, metadata={"domain": listing.employer_domain})
    db.commit()
    m = db.scalar(select(JobMatch).where(JobMatch.user_id == user.id, JobMatch.job_listing_id == listing.id))
    assert m is not None
    return m


# ---------------------------------------------------------------- match actions ------------------
def get_listing_for_user(db: Session, user: User, listing_id: uuid.UUID) -> tuple[JobListing, JobMatch]:
    m = db.scalar(select(JobMatch).where(JobMatch.user_id == user.id, JobMatch.job_listing_id == listing_id))
    listing = db.get(JobListing, listing_id)
    if m is None or listing is None:
        raise NotFoundError("Job not found")
    return listing, m


def resolve_job_ref(db: Session, user: User, ref: str) -> JobListing:
    num = re.sub(r"[^0-9]", "", ref)
    if not num:
        raise NotFoundError(f"Job '{ref}' not found")
    listing = db.scalar(select(JobListing).where(JobListing.ref_number == int(num)))
    if listing is None or db.scalar(select(JobMatch.id).where(JobMatch.user_id == user.id,
                                                              JobMatch.job_listing_id == listing.id)) is None:
        raise NotFoundError(f"Job '{ref}' not found")
    return listing


def save_job(db: Session, user: User, listing_id: uuid.UUID) -> JobMatch:
    _, m = get_listing_for_user(db, user, listing_id)
    m.status, m.dismissed_at = "shortlisted", None
    audit.record(db, user_id=user.id, event_type="jobs.saved", resource_type="job_listing", resource_id=listing_id)
    db.commit()
    return m


def dismiss_job(db: Session, user: User, listing_id: uuid.UUID, reason: str | None) -> JobMatch:
    _, m = get_listing_for_user(db, user, listing_id)
    m.status, m.dismissed_at, m.feedback_reason = "dismissed", datetime.now(UTC), (reason or "")[:500] or None
    audit.record(db, user_id=user.id, event_type="jobs.dismissed", resource_type="job_listing", resource_id=listing_id)
    db.commit()
    return m


FEEDBACK_LABELS = {"relevant", "not_relevant", "applied", "interview", "rejected", "offer", "scam"}


def job_feedback(db: Session, user: User, listing_id: uuid.UUID, label: str, reason: str | None) -> dict[str, Any]:
    """JOB-023: tune ranking from feedback — hard constraints are never silently changed."""
    if label not in FEEDBACK_LABELS:
        raise ValidationFailed(f"label must be one of {sorted(FEEDBACK_LABELS)}")
    listing, m = get_listing_for_user(db, user, listing_id)
    m.feedback, m.feedback_reason = label, (reason or "")[:500] or None
    prefs = get_preferences(db, user)
    adj = dict(prefs.learned_adjustments or {})
    fams = dict(adj.get("role_family", {}))
    from app.core.taxonomy import role_families_for_title

    delta = {"relevant": 2, "applied": 2, "interview": 3, "offer": 3, "not_relevant": -2, "rejected": 0, "scam": 0}[label]
    for f in role_families_for_title(listing.title):
        fams[f] = max(-10, min(10, int(fams.get(f, 0)) + delta))
    adj["role_family"] = fams
    prefs.learned_adjustments = adj
    suggestions: list[str] = []
    if label == "scam" and listing.employer_name not in (prefs.blocked_employers or []):
        suggestions.append(f"Consider adding '{listing.employer_name}' to your blocked employers (not added "
                           "automatically).")
    audit.record(db, user_id=user.id, event_type="jobs.feedback", resource_type="job_listing", resource_id=listing.id,
                 metadata={"label": label})
    db.commit()
    upsert_match(db, user, prefs, listing)
    db.commit()
    return {"label": label, "learned_adjustments": adj, "suggestions": suggestions}


def pause(db: Session, user: User, scope: str, paused: bool) -> dict[str, Any]:
    """Kill switch (§B.10): backend-enforced pause of discovery / preparation / submissions."""
    if scope not in ("discovery", "preparation", "submissions", "all"):
        raise ValidationFailed("scope must be discovery, preparation, submissions or all")
    prefs = get_preferences(db, user)
    if scope in ("discovery", "all"):
        prefs.discovery_paused = paused
    if scope in ("preparation", "all"):
        prefs.preparation_paused = paused
    if scope in ("submissions", "all"):
        prefs.submissions_paused = paused
    report: dict[str, Any] = {"scope": scope, "paused": paused}
    if paused and scope in ("submissions", "all"):
        from app.applications.policy import halt_submissions

        report.update(halt_submissions(db, user))
    audit.record(db, user_id=user.id, event_type="jobs.paused" if paused else "jobs.resumed",
                 resource_type="job_search_preferences", resource_id=prefs.id, metadata=report)
    db.commit()
    return report


def market_insights(db: Session, user: User, min_sample: int = 30) -> dict[str, Any]:
    """JOB-027 (P2): only with enough dated, sourced listings; discloses sample size & limits."""
    since = datetime.now(UTC) - timedelta(days=60)
    listings = [db.get(JobListing, m.job_listing_id) for m in
                db.scalars(select(JobMatch).where(JobMatch.user_id == user.id)).all()]
    sample = [li for li in listings if li and li.posted_at and li.posted_at >= since and li.risk_level != "high"]
    result: dict[str, Any] = {"sample_size": len(sample), "window_days": 60, "min_sample": min_sample,
                              "limitations": "Based only on listings RolePilot discovered from your enabled sources; "
                                             "not representative of the whole market."}
    if len(sample) < min_sample:
        result["available"] = False
        result["message"] = f"Need at least {min_sample} recent listings for insights (have {len(sample)})."
        return result
    from collections import Counter

    skills = Counter(s for li in sample for s in (li.skills_required or []))
    comp = [li for li in sample if li.compensation_currency == "USD" and li.compensation_max
            and li.compensation_period == "year"]
    result.update({"available": True, "top_required_skills": skills.most_common(15),
                   "usd_annual_compensation": {"n": len(comp),
                                               "min": min((c.compensation_min or 0) for c in comp) if comp else None,
                                               "max": max((c.compensation_max or 0) for c in comp) if comp else None}})
    return result
