"""Steps 11–13: job preferences, source registry, connectors, normalisation, dedup, scheduler,
verification, scoring, inbox and notifications (Part B, JOB-001 … JOB-010, JOB-021 … JOB-027)."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta

import httpx
import pytest
from sqlalchemy import select

from app.jobs import scheduler
from app.jobs.normalization import canonical_url, parse_compensation, parse_eligibility, parse_relative_date
from app.jobs.safe_fetch import UnsafeURL, safe_get, validate_url
from app.jobs.sources.base import SourceError
from app.jobs.sources.connectors import GreenhouseBoardConnector, RemotiveConnector
from app.models.jobs import JobListing, JobMatch, JobSearchPreferences, JobSearchRun, JobSource
from app.models.system import Notification
from tests.conftest import onboard

FIXTURE_TERMS = ["engineer", "developer", "analyst", "react", "python", "data"]


def setup_jobs(client, auth, **prefs):
    onboard(client, auth)
    body = {"user_country": "Nigeria", "timezone": "Africa/Lagos", "include_terms": [], "notify_min_score": 30, **prefs}
    r = client.put("/api/v1/jobs/preferences", headers=auth, json=body)
    assert r.status_code == 200, r.text
    client.post("/api/v1/jobs/preferences/refresh-skills", headers=auth)
    return r.json()


def run_search(client, auth, terms=None):
    r = client.post("/api/v1/jobs/search-runs", headers=auth, json={"terms": terms or FIXTURE_TERMS})
    assert r.status_code == 202, r.text
    return r.json()


def jobs_by_title(client, auth, include_excluded=True):
    items = client.get("/api/v1/jobs", headers=auth, params={"include_excluded": include_excluded,
                                                             "page_size": 100}).json()["items"]
    return {i["listing"]["title"]: i for i in items}


# ---------------------------------------------------------------- preferences & skills -----------
def test_preferences_validation_and_profile_skills(client, auth):
    prefs = setup_jobs(client, auth)
    skills = {s["skill"]: s for s in client.get("/api/v1/jobs/preferences", headers=auth).json()["job_skills"]}
    assert skills["FastAPI"]["source"] == "profile" and skills["FastAPI"]["evidence"]
    assert skills.get("Kubernetes", {}).get("source") in (None, "interest")  # interest ≠ matchable skill
    assert len(prefs["next_runs"]) == 2
    for bad in ({"run_times": ["25:00"]}, {"timezone": "Nowhere/Land"}, {"work_types": ["gig"]},
                {"salary_currency": "dollars"}, {"score_weights": {"skills": 0.9}}):
        assert client.put("/api/v1/jobs/preferences", headers=auth, json=bad).status_code == 422


def test_user_added_skills_are_kept(client, auth):
    setup_jobs(client, auth)
    r = client.put("/api/v1/jobs/preferences", headers=auth, json={"job_skills": [{"skill": "Flutter"}]})
    assert any(s["skill"] == "Flutter" and s["source"] == "user" for s in r.json()["job_skills"])


# ---------------------------------------------------------------- source registry ---------------
def test_sources_disabled_until_terms_review(client, auth, db):
    srcs = {s["provider_key"]: s for s in client.get("/api/v1/jobs/sources", headers=auth).json()}
    assert srcs["remotive"]["enabled"] is False and srcs["remotive"]["terms_review_status"] == "pending"
    assert srcs["linkedin_jobs"]["capabilities_json"]["search"] is False
    assert all(not s["capabilities_json"]["submit_application"] for s in srcs.values())
    rid = srcs["remotive"]["id"]
    r = client.post(f"/api/v1/jobs/sources/{rid}/enable", headers=auth, json={"enabled": True})
    assert r.status_code == 422 and r.json()["error"]["code"] == "terms_review_required"
    li = srcs["linkedin_jobs"]["id"]
    r = client.post(f"/api/v1/jobs/sources/{li}/terms-review", headers=auth,
                    json={"status": "approved", "notes": "Trying to approve without access"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "no_authorized_access"
    ok = client.post(f"/api/v1/jobs/sources/{rid}/terms-review", headers=auth,
                     json={"status": "approved", "notes": "Reviewed API docs: attribution + low rate"})
    assert ok.json()["terms_review_status"] == "approved"
    assert client.post(f"/api/v1/jobs/sources/{rid}/enable", headers=auth, json={"enabled": True}).json()["enabled"]


def test_db_constraint_blocks_enabling_unreviewed_source(db):
    from sqlalchemy.exc import IntegrityError

    db.add(JobSource(provider_key="rogue", display_name="r", connector_type="api", enabled=True))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_non_admin_cannot_review_terms(client, auth):
    from tests.conftest import register_and_login

    other = register_and_login(client, "member@example.com")
    sid = client.get("/api/v1/jobs/sources", headers=auth).json()[0]["id"]
    r = client.post(f"/api/v1/jobs/sources/{sid}/terms-review", headers=other,
                    json={"status": "approved", "notes": "member trying to approve"})
    assert r.status_code == 403


# ---------------------------------------------------------------- normalisation ---------------------
def test_canonical_url_strips_tracking():
    assert canonical_url("https://WWW.Example.com/jobs/1/?utm_source=x&id=5#top") == "https://example.com/jobs/1?id=5"


@pytest.mark.parametrize("text,expected", [
    ("$90,000 - $120,000 per year", (90000, 120000, "USD", "year")),
    ("EUR 55,000 - 70,000 per year", (55000, 70000, "EUR", "year")),
    ("$4,000 - $6,000 per month", (4000, 6000, "USD", "month")),
    ("$110k-$140k", (110000, 140000, "USD", "year")),
    ("NGN 6,000,000 - 9,000,000 per year", (6_000_000, 9_000_000, "NGN", "year")),
])
def test_compensation_parsing(text, expected):
    c = parse_compensation(text)
    assert (c.min, c.max, c.currency, c.period) == expected


def test_eligibility_preserves_exact_wording_and_never_assumes():
    e = parse_eligibility("Remote — EMEA (Europe, Middle East & Africa)")
    assert e.status == "explicit_regions" and "emea" in e.regions and e.text.startswith("Remote — EMEA")
    us = parse_eligibility("Remote (US only)")
    assert us.status == "restricted" and "us" in us.regions
    assert parse_eligibility("Remote").status == "unclear"
    assert parse_eligibility("Remote — Worldwide").status == "explicit_worldwide"


def test_relative_dates():
    ref = datetime(2026, 10, 27, tzinfo=UTC)
    assert parse_relative_date("Posted 3 days ago", ref) == ref - timedelta(days=3)
    assert parse_relative_date("today", ref) is None


# ---------------------------------------------------------------- discovery runs --------------------
def test_manual_search_dedup_eligibility_and_scam_handling(client, auth, db):
    setup_jobs(client, auth)
    out = run_search(client, auth)
    assert out["sources"] >= 1
    jobs = jobs_by_title(client, auth)
    # Near-duplicate across URLs (tracking params / punctuation) collapses to one listing.
    assert sum(1 for t in jobs if t.startswith("Senior Frontend Engineer")) == 1
    fe = next(v for t, v in jobs.items() if t.startswith("Senior Frontend Engineer"))
    assert fe["listing"]["eligibility_status"] == "explicit_worldwide"
    assert fe["match"]["eligibility_evidence_json"]["employer_wording"] == "Remote — Worldwide"
    # US-only role → hard-excluded for a Nigeria-based user, never silently assumed eligible.
    us = jobs["Full Stack Developer"]["match"]
    assert us["hard_excluded"] and "location_ineligible" in us["exclusion_reasons"]
    # Scam listing blocked with evidence, and phrased as risk — not certainty.
    scam = jobs["Remote Junior Developer — Start Today"]
    assert scam["listing"]["listing_status"] == "blocked_suspected_fraud"
    codes = {f["code"] for f in scam["listing"]["risk_flags"]}
    assert {"upfront_payment", "crypto_or_gift_cards", "off_platform_contact"} <= codes
    assert all(f["evidence"] for f in scam["listing"]["risk_flags"] if f["severity"] == "high")
    assert scam["match"]["hard_excluded"] and scam["match"]["score"] == 0
    # Expired listing excluded regardless of score.
    devops = jobs["DevOps Engineer (Kubernetes, AWS)"]
    assert devops["listing"]["listing_status"] == "expired" and devops["match"]["hard_excluded"]
    # Unclear eligibility → flagged, scored as unknown (never favourable).
    ai = jobs["AI Automation Engineer (LLM applications)"]
    assert ai["listing"]["eligibility_status"] == "unclear"
    assert "eligibility" in ai["match"]["score_breakdown_json"]["unknown"]
    assert ai["match"]["score_breakdown_json"]["components"]["eligibility"] == 20.0


def test_score_breakdown_explanations_required_vs_preferred(client, auth):
    setup_jobs(client, auth)
    run_search(client, auth)
    fe = next(v for t, v in jobs_by_title(client, auth).items() if t.startswith("Senior Frontend"))
    m = fe["match"]
    assert set(m["score_breakdown_json"]["components"]) == {"skills", "role", "eligibility", "seniority",
                                                             "compensation", "freshness", "credibility"}
    assert "React" in m["matched_skills"] and "not a hiring probability" in m["score_breakdown_json"]["disclaimer"]
    detail = client.get(f"/api/v1/jobs/{fe['listing']['id']}", headers=auth).json()
    assert detail["requirements_required"] and detail["requirements_preferred"]
    assert detail["provenance"] and detail["provenance"][0]["source_url"].startswith("https://")
    assert detail["listing"]["last_checked_at"]


def test_prompt_injection_in_job_description_is_inert(client, auth, db):
    setup_jobs(client, auth)
    run_search(client, auth)
    qa = jobs_by_title(client, auth)["QA Automation Engineer (Playwright)"]
    assert qa["listing"]["injection_suspected"] is True
    assert any(f["code"] == "contains_instructions" for f in qa["listing"]["risk_flags"])
    assert any(f["code"] == "lookalike_domain" for f in qa["listing"]["risk_flags"])
    # Nothing was prepared or submitted because of the description's instructions.
    assert client.get("/api/v1/applications", headers=auth).json() == []


def test_repeated_runs_are_idempotent_and_dont_renotify(client, auth, db):
    setup_jobs(client, auth)
    run_search(client, auth)
    n1 = db.scalars(select(Notification).where(Notification.type == "job_match")).all()
    listings1 = db.scalars(select(JobListing)).all()
    run_search(client, auth)
    n2 = db.scalars(select(Notification).where(Notification.type == "job_match")).all()
    assert len(n1) == len(n2) and len(n1) > 0
    assert len(db.scalars(select(JobListing)).all()) == len(listings1)
    assert all(n.item_status in ("new", "unverified") for n in n1)


def test_exclusion_command_style_preferences_rescore(client, auth):
    setup_jobs(client, auth)
    run_search(client, auth)
    intern = jobs_by_title(client, auth)["Frontend Intern (Unpaid)"]
    assert not intern["match"]["hard_excluded"]
    client.put("/api/v1/jobs/preferences", headers=auth, json={"exclude_terms": ["unpaid"]})
    intern = jobs_by_title(client, auth)["Frontend Intern (Unpaid)"]
    assert intern["match"]["hard_excluded"] and any(r.startswith("excluded_terms") for r in intern["match"]["exclusion_reasons"])


def test_blocked_employer_and_save_dismiss_feedback(client, auth):
    setup_jobs(client, auth)
    run_search(client, auth)
    jobs = jobs_by_title(client, auth)
    data = jobs["Data Analyst (Python, SQL)"]
    assert data["listing"]["eligibility_status"] in ("explicit_regions", "restricted")
    lid = data["listing"]["id"]
    assert client.post(f"/api/v1/jobs/{lid}/save", headers=auth).json()["status"] == "shortlisted"
    fb = client.post(f"/api/v1/jobs/{lid}/feedback", headers=auth, json={"label": "relevant"}).json()
    assert fb["learned_adjustments"]["role_family"]
    scam = jobs["Remote Junior Developer — Start Today"]["listing"]["id"]
    sfb = client.post(f"/api/v1/jobs/{scam}/feedback", headers=auth, json={"label": "scam"}).json()
    assert sfb["suggestions"]  # suggestion only — hard constraints are not silently changed
    prefs = client.get("/api/v1/jobs/preferences", headers=auth).json()
    assert prefs["blocked_employers"] == []
    client.put("/api/v1/jobs/preferences", headers=auth, json={"blocked_employers": ["Lagoon Data (sample)"]})
    py = jobs_by_title(client, auth)["Python Backend Engineer (FastAPI)"]
    assert "blocked_employer" in py["match"]["exclusion_reasons"]
    assert client.post(f"/api/v1/jobs/{lid}/dismiss", headers=auth, json={"reason": "no"}).json()["status"] == "dismissed"


def test_source_outage_isolated(client, auth, db, monkeypatch):
    """A failing connector must not block other sources or duplicate notifications."""
    setup_jobs(client, auth)
    src = db.scalar(select(JobSource).where(JobSource.provider_key == "rss"))
    src.terms_review_status, src.enabled = "approved", True
    db.commit()
    from app.jobs.sources import connectors

    def boom(self, query, cursor):
        raise SourceError("http_503", "Source is temporarily unavailable", retryable=True)

    monkeypatch.setattr(connectors.RSSFeedConnector, "search", boom)
    import app.jobs.service as svc

    orig = svc.execute_run_group
    monkeypatch.setattr(svc, "execute_run_group", lambda db, u, g: orig(db, u, g, backoff_base=0))
    monkeypatch.setattr("app.workers.tasks.execute_job_search_group.delay",
                        lambda uid, gid: orig(__import__("app.core.db", fromlist=["x"]).session_factory()(),
                                              uuid.UUID(uid), uuid.UUID(gid), backoff_base=0))
    run_search(client, auth)
    runs = client.get("/api/v1/jobs/search-runs", headers=auth).json()
    statuses = {r["status"] for r in runs}
    assert "failed" in statuses and "completed" in statuses
    failed = next(r for r in runs if r["status"] == "failed")
    assert failed["attempts"] == 3 and "http_503" in failed["error_summary"]
    sources = {s["provider_key"]: s for s in client.get("/api/v1/jobs/sources", headers=auth).json()}
    assert sources["rss"]["health_status"] == "failing" and sources["fixture"]["health_status"] == "healthy"
    assert jobs_by_title(client, auth)  # fixture results still arrived


def test_manual_url_import_with_text_and_ssrf_block(client, auth):
    setup_jobs(client, auth)
    r = client.post("/api/v1/jobs/manual", headers=auth, json={
        "url": "http://127.0.0.1/admin", "text": "x"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "unsafe_url"
    for bad in ("file:///etc/passwd", "http://169.254.169.254/latest/meta-data", "https://user:pw@example.com/x",
                "http://localhost/x", "http://10.0.0.5/x", "https://example.com:8443/x"):
        assert client.post("/api/v1/jobs/manual", headers=auth, json={"url": bad, "text": "t"}).status_code == 422


def test_ssrf_redirect_to_private_ip_blocked():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "93.184.216.34":
            return httpx.Response(302, headers={"location": "http://192.168.1.1/secret"})
        return httpx.Response(200, text="should never be reached")

    with pytest.raises(UnsafeURL):
        safe_get("http://93.184.216.34/job", transport=httpx.MockTransport(handler), resolve=False)
    assert validate_url("https://93.184.216.34/ok", resolve=False)


def test_connector_contracts_with_mocked_apis():
    def remotive(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"jobs": [{"id": 1, "url": "https://remotive.com/job/1", "title": "React Dev",
                                                   "company_name": "Acme", "candidate_required_location": "Worldwide",
                                                   "description": "<p>React</p>", "publication_date": "2026-10-20T00:00:00"}]})

    conn = RemotiveConnector(transport=httpx.MockTransport(remotive))
    page = conn.search(__import__("app.jobs.sources.base", fromlist=["x"]).SearchQuery(terms=["react"]), None)
    nj = conn.normalize(page.records[0])
    assert nj.eligibility_text == "Worldwide" and nj.description_text == "React"

    def quota(request):
        return httpx.Response(429, headers={"retry-after": "120"})

    with pytest.raises(SourceError) as e:
        RemotiveConnector(transport=httpx.MockTransport(quota)).search(
            __import__("app.jobs.sources.base", fromlist=["x"]).SearchQuery(terms=["x"]), None)
    assert e.value.code == "rate_limited" and e.value.retry_after == 120

    def malformed(request):
        return httpx.Response(200, json={"unexpected": True})

    with pytest.raises(SourceError):
        RemotiveConnector(transport=httpx.MockTransport(malformed)).search(
            __import__("app.jobs.sources.base", fromlist=["x"]).SearchQuery(terms=["x"]), None)

    def gh(request):
        if "boards" in request.url.path and request.url.path.endswith("/jobs"):
            return httpx.Response(200, json={"jobs": [{"id": 9, "title": "Python Engineer", "absolute_url":
                                                        "https://boards.greenhouse.io/acme/jobs/9", "location":
                                                        {"name": "Remote - EMEA"}, "content": "&lt;p&gt;Python&lt;/p&gt;"}]})
        return httpx.Response(404)

    g = GreenhouseBoardConnector(config={"boards": ["acme"]}, transport=httpx.MockTransport(gh))
    recs = g.search(__import__("app.jobs.sources.base", fromlist=["x"]).SearchQuery(terms=["python"]), None).records
    assert g.normalize(recs[0]).external_id == "acme:9"


# ---------------------------------------------------------------- scheduler -----------------------
def _prefs(tz="Africa/Lagos", times=("08:00", "18:00")):
    return JobSearchPreferences(user_id=uuid.uuid4(), timezone=tz, run_times=list(times))


def test_twice_daily_slots_in_user_timezone():
    slots = scheduler.slot_times(["08:00", "18:00"], "Africa/Lagos", date(2026, 10, 27))
    assert [t.hour for _, t in slots] == [7, 17]  # Lagos is UTC+1


def test_dst_spring_forward_and_fall_back():
    gap = scheduler.slot_times(["02:30"], "America/New_York", date(2026, 3, 8))  # 02:30 doesn't exist
    assert gap[0][1] == datetime(2026, 3, 8, 7, 30, tzinfo=UTC)
    amb = scheduler.slot_times(["01:30"], "America/New_York", date(2026, 11, 1))  # occurs twice
    assert amb[0][1] == datetime(2026, 11, 1, 5, 30, tzinfo=UTC)  # first occurrence (EDT)
    summer = scheduler.slot_times(["08:00"], "Europe/London", date(2026, 7, 1))[0][1]
    winter = scheduler.slot_times(["08:00"], "Europe/London", date(2026, 12, 1))[0][1]
    assert summer.hour == 7 and winter.hour == 8


def test_missed_run_recovery_runs_only_latest_slot():
    p = _prefs(tz="UTC")
    now = datetime(2026, 10, 27, 19, 0, tzinfo=UTC)  # both 08:00 and 18:00 passed
    key, t = scheduler.latest_due_slot(p, now)
    assert t.hour == 18
    assert scheduler.latest_due_slot(p, datetime(2026, 10, 28, 5, 0, tzinfo=UTC))[1].hour == 18  # 11h later: recover
    assert scheduler.latest_due_slot(p, datetime(2026, 10, 28, 7, 30, tzinfo=UTC)) is None  # 13.5h: too old, skip
    assert scheduler.latest_due_slot(_prefs(tz="UTC", times=("08:00",)), datetime(2026, 10, 28, 7, 0,
                                                                                    tzinfo=UTC)) is None


def test_dispatch_is_idempotent_per_slot(client, auth, db):
    setup_jobs(client, auth, timezone="UTC")
    now = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    p = db.scalars(select(JobSearchPreferences)).first()
    p.run_times = [f"{(now - timedelta(hours=1)).hour:02d}:00"]
    db.commit()
    first = scheduler.dispatch(db, now=now, enqueue=False)
    second = scheduler.dispatch(db, now=now + timedelta(minutes=5), enqueue=False)
    assert len(first) == 1 and second == []
    keys = {r.slot_key for r in db.scalars(select(JobSearchRun).where(JobSearchRun.trigger_type == "scheduled"))}
    assert len(keys) == 1


def test_pause_discovery_blocks_runs(client, auth, db):
    setup_jobs(client, auth)
    client.post("/api/v1/jobs/pause", headers=auth, json={"scope": "discovery", "paused": True})
    r = client.post("/api/v1/jobs/search-runs", headers=auth, json={})
    assert r.status_code == 422 and r.json()["error"]["code"] == "discovery_paused"
    assert scheduler.dispatch(db, enqueue=False) == []


def test_saved_searches_metrics_and_insights_disclosure(client, auth):
    setup_jobs(client, auth)
    s = client.post("/api/v1/jobs/saved-searches", headers=auth, json={"name": "Py", "query": "python,fastapi"})
    assert s.status_code == 201
    run_search(client, auth)
    m = client.get("/api/v1/jobs/metrics", headers=auth).json()
    assert m["runs"]["total"] >= 1 and m["matches"]["total"] >= 1
    ins = client.get("/api/v1/jobs/insights", headers=auth).json()
    assert ins["available"] is False and ins["sample_size"] < ins["min_sample"] and ins["limitations"]


def test_dashboard_job_cards(client, auth):
    setup_jobs(client, auth)
    run_search(client, auth)
    dash = client.get("/api/v1/dashboard", headers=auth).json()["jobs"]
    assert dash["top_matches"] and dash["source_health"] and len(dash["next_searches"]) == 2
    assert dash["last_search"]["status"] in ("completed", "skipped", "failed")


def test_job_cross_user_isolation(client, auth):
    from tests.conftest import register_and_login

    setup_jobs(client, auth)
    run_search(client, auth)
    jid = next(iter(jobs_by_title(client, auth).values()))["listing"]["id"]
    other = register_and_login(client, "spy@example.com")
    assert client.get(f"/api/v1/jobs/{jid}", headers=other).status_code == 404
    assert client.post(f"/api/v1/jobs/{jid}/prepare-application", headers=other).status_code == 404
    assert client.get("/api/v1/jobs", headers=other).json()["total"] == 0


def test_listing_db_uniqueness(db):
    from sqlalchemy.exc import IntegrityError

    for ref in (1, 2):
        db.add(JobListing(ref_number=ref, canonical_url="https://x.example/j", employer_name="E", title="T",
                          content_hash="h"))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    assert db.scalars(select(JobMatch)).all() == []


def test_sample_listings_stay_out_of_real_environments(client, auth, db, monkeypatch):
    """Bundled sample jobs use unreachable *.example links: never enabled or shown outside tests."""
    from app.core.config import get_settings
    from app.jobs.service import ensure_sources

    setup_jobs(client, auth)
    run_search(client, auth)
    assert any(".example/" in j["listing"]["canonical_url"] for j in jobs_by_title(client, auth).values())
    monkeypatch.setattr(get_settings(), "environment", "development")
    r = client.get("/api/v1/jobs", headers=auth, params={"include_excluded": True}).json()
    assert r["items"] == [] or not any(".example/" in i["listing"]["canonical_url"] for i in r["items"])
    fixture = next(s for s in ensure_sources(db) if s.provider_key == "fixture")
    assert fixture.enabled is False
