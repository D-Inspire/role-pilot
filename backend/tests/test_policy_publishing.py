"""Steps 6, 8, 9: policy engine, approvals, integrations, publishing worker, auto-publish (Modules F, G)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlparse

import pytest
from sqlalchemy import select

from app.core.text import content_hash
from app.integrations.sandbox import SANDBOX
from app.models.content import Draft
from app.models.publishing import ConnectedAccount, PublishingJob, SecretRecord
from app.policy.state_machine import can_transition
from app.publishing.reconciliation import reconcile_job
from app.publishing.worker import execute_job, recover_stale_leases
from tests.conftest import onboard


def connect(client, auth, platform="linkedin"):
    r = client.post(f"/api/v1/integrations/{platform}/connect", headers=auth)
    assert r.status_code == 200, r.text
    state = parse_qs(urlparse(r.json()["authorization_url"]).query)["state"][0]
    cb = client.get(f"/api/v1/integrations/{platform}/callback", params={"code": "c0de", "state": state},
                    follow_redirects=False)
    assert cb.status_code in (302, 307) and "connected" in cb.headers["location"], cb.headers.get("location")
    accounts = client.get("/api/v1/integrations", headers=auth).json()["accounts"]
    return next(a for a in accounts if a["platform"] == platform)


def make_draft(client, auth, platform="linkedin"):
    onboard(client, auth)
    client.post("/api/v1/topics/discover", headers=auth)
    topic = client.get("/api/v1/topics", headers=auth).json()[0]
    return client.post("/api/v1/drafts", headers=auth, json={"topic_id": topic["id"], "platforms": [platform]}).json()[0]


def approve(client, auth, draft, account_id=None):
    return client.post(f"/api/v1/drafts/{draft['id']}/approve", headers=auth,
                       json={"revision": draft["revision_number"], "connected_account_id": account_id,
                             "acknowledge_risks": True})


# ---------------------------------------------------------------- state machine & approvals ---
def test_state_machine_transitions():
    assert can_transition("draft", "needs_review") and can_transition("approved", "scheduled")
    assert not can_transition("published", "draft") and not can_transition("rejected", "published")
    assert not can_transition("needs_review", "published")


def test_cannot_schedule_without_approval(client, auth):
    acct = connect(client, auth)
    d = make_draft(client, auth)
    r = client.post(f"/api/v1/drafts/{d['id']}/schedule", headers=auth, json={"connected_account_id": acct["id"]})
    assert r.status_code == 422 and r.json()["error"]["code"] == "approval_required"


def test_risk_acknowledgement_required_for_flagged_drafts(client, auth):
    d = make_draft(client, auth)
    assert "uncertain_research" in d["risk_flags"]  # sample data is never auto-trusted
    r = client.post(f"/api/v1/drafts/{d['id']}/approve", headers=auth, json={"revision": 1})
    assert r.status_code == 422 and r.json()["error"]["code"] == "risk_acknowledgement_required"


def test_stale_revision_approval_rejected(client, auth):
    d = make_draft(client, auth)
    client.patch(f"/api/v1/drafts/{d['id']}", headers=auth, json={"content": d["content"] + "\n\nEdit."})
    r = client.post(f"/api/v1/drafts/{d['id']}/approve", headers=auth, json={"revision": 1, "acknowledge_risks": True})
    assert r.status_code == 422 and r.json()["error"]["code"] == "stale_revision"


def test_material_edit_invalidates_approval_and_cancels_job(client, auth):
    acct = connect(client, auth)
    d = make_draft(client, auth)
    assert approve(client, auth, d, acct["id"]).status_code == 200
    when = (datetime.now(UTC) + timedelta(days=1)).isoformat()
    s = client.post(f"/api/v1/drafts/{d['id']}/schedule", headers=auth,
                    json={"connected_account_id": acct["id"], "scheduled_at": when})
    assert s.status_code == 200 and s.json()["job"]["status"] == "scheduled"
    edited = client.patch(f"/api/v1/drafts/{d['id']}", headers=auth, json={"hook": "A different hook."}).json()
    assert edited["status"] == "needs_review" and edited["valid_approval_id"] is None
    assert edited["approvals"][0]["invalidated_at"] is not None
    assert edited["jobs"][0]["status"] == "cancelled"


def test_blocked_draft_cannot_be_approved(client, auth, db):
    d = make_draft(client, auth)
    client.patch(f"/api/v1/drafts/{d['id']}", headers=auth,
                 json={"content": "I led a team of 40 engineers at my company and grew revenue 300%. [1]"})
    r = client.post(f"/api/v1/drafts/{d['id']}/approve", headers=auth, json={"revision": 2, "acknowledge_risks": True})
    assert r.status_code == 422 and r.json()["error"]["code"] == "draft_blocked"


def test_reject_and_idempotent_approve(client, auth):
    d = make_draft(client, auth)
    h = {**auth, "Idempotency-Key": "approve-1"}
    body = {"revision": 1, "acknowledge_risks": True}
    a1 = client.post(f"/api/v1/drafts/{d['id']}/approve", headers=h, json=body)
    a2 = client.post(f"/api/v1/drafts/{d['id']}/approve", headers=h, json=body)
    assert a1.json()["id"] == a2.json()["id"]
    conflict = client.post(f"/api/v1/drafts/{d['id']}/approve", headers=h, json={**body, "reason": "different"})
    assert conflict.status_code == 409
    d2 = client.get(f"/api/v1/drafts/{d['id']}", headers=auth).json()
    assert len([a for a in d2["approvals"] if a["decision"] == "approved"]) == 1


# ---------------------------------------------------------------- integrations -------------------
def test_connect_stores_encrypted_token_never_plaintext(client, auth, db):
    acct = connect(client, auth)
    assert acct["authorization_status"] == "connected" and acct["is_sandbox"] is True
    assert "w_member_social" in acct["granted_permissions"]
    rec = db.scalars(select(SecretRecord)).first()
    assert rec is not None and "li-sandbox" not in rec.ciphertext
    listing = client.get("/api/v1/integrations", headers=auth).text
    assert "li-sandbox" not in listing and "token" not in acct


def test_oauth_state_cannot_be_replayed(client, auth):
    r = client.post("/api/v1/integrations/x/connect", headers=auth)
    state = parse_qs(urlparse(r.json()["authorization_url"]).query)["state"][0]
    client.get("/api/v1/integrations/x/callback", params={"code": "a", "state": state}, follow_redirects=False)
    again = client.get("/api/v1/integrations/x/callback", params={"code": "a", "state": state}, follow_redirects=False)
    assert "invalid_oauth_state" in again.headers["location"]


def test_mobile_connect_returns_to_the_app_and_marker_cannot_be_forged(client, auth):
    r = client.post("/api/v1/integrations/linkedin/connect", headers=auth, params={"client": "mobile"})
    state = parse_qs(urlparse(r.json()["authorization_url"]).query)["state"][0]
    cb = client.get("/api/v1/integrations/linkedin/callback", params={"code": "c", "state": state}, follow_redirects=False)
    assert cb.headers["location"].startswith("rolepilot://app/accounts?connected=linkedin")
    # Stripping the marker from a mobile state (or adding it to a web one) no longer matches any stored state.
    web = client.post("/api/v1/integrations/x/connect", headers=auth)
    web_state = parse_qs(urlparse(web.json()["authorization_url"]).query)["state"][0]
    forged = client.get("/api/v1/integrations/x/callback", params={"code": "c", "state": web_state + ".m"},
                        follow_redirects=False)
    assert "invalid_oauth_state" in forged.headers["location"]
    assert client.post("/api/v1/integrations/x/connect", headers=auth, params={"client": "tv"}).status_code == 422


def test_facebook_pages_and_x_connections_independent(client, auth):
    fb = connect(client, auth, "facebook")
    x = connect(client, auth, "x")
    assert fb["account_type"] == "page" and x["account_type"] == "user"
    accounts = client.get("/api/v1/integrations", headers=auth).json()
    platforms = {p["platform"]: p for p in accounts["platforms"]}
    assert "Pages only" in platforms["facebook"]["notes"]


def test_disconnect_revokes_and_cancels_jobs(client, auth, db):
    acct = connect(client, auth)
    d = make_draft(client, auth)
    approve(client, auth, d, acct["id"])
    client.post(f"/api/v1/drafts/{d['id']}/schedule", headers=auth,
                json={"connected_account_id": acct["id"], "scheduled_at": (datetime.now(UTC) + timedelta(days=2)).isoformat()})
    assert client.delete(f"/api/v1/integrations/{acct['id']}", headers=auth).status_code == 422  # needs confirm
    r = client.delete(f"/api/v1/integrations/{acct['id']}?confirm=true", headers=auth).json()
    assert r["tokens_deleted"] and r["jobs_cancelled"] == 1 and r["revoked_at_platform"]
    assert db.scalars(select(SecretRecord)).all() == []


# ---------------------------------------------------------------- publishing --------------------
def _scheduled_job(client, auth, platform="linkedin", future=False):
    acct = connect(client, auth, platform)
    d = make_draft(client, auth, platform)
    assert approve(client, auth, d, acct["id"]).status_code == 200
    body = {"connected_account_id": acct["id"]}
    if future:
        body["scheduled_at"] = (datetime.now(UTC) + timedelta(hours=1)).isoformat()
    s = client.post(f"/api/v1/drafts/{d['id']}/schedule", headers=auth, json=body)
    assert s.status_code == 200, s.text
    return d, acct, s.json()["job"]


def test_publish_now_succeeds_and_records_result(client, auth):
    d, _, job = _scheduled_job(client, auth)
    jobs = client.get("/api/v1/publishing/jobs", headers=auth).json()
    assert jobs[0]["status"] == "published" and jobs[0]["external_post_id"].startswith("urn:li:share:")
    assert client.get(f"/api/v1/drafts/{d['id']}", headers=auth).json()["status"] == "published"
    assert len(SANDBOX.posts["linkedin"]) == 1
    attempts = client.get(f"/api/v1/publishing/jobs/{job['id']}/attempts", headers=auth).json()
    assert attempts[0]["outcome"] == "published"


def test_rescheduling_published_content_is_refused(client, auth):
    d, acct, _ = _scheduled_job(client, auth)
    r = client.post(f"/api/v1/drafts/{d['id']}/schedule", headers=auth, json={"connected_account_id": acct["id"]})
    assert r.status_code == 422 or r.json()["error"]["code"] in ("already_published", "approval_required")
    assert len(SANDBOX.posts["linkedin"]) == 1


def test_timeout_after_send_reconciles_without_duplicate(client, auth, db):
    """§16.5-12: recover from a simulated timeout without a duplicate post."""
    SANDBOX.inject("linkedin", "timeout_after_send")
    d, _, job = _scheduled_job(client, auth)
    # The eager reconcile ran right away and found the post that the platform did create.
    j = db.get(PublishingJob, uuid.UUID(job["id"]))
    db.refresh(j)
    assert j.status == "published" and len(SANDBOX.posts["linkedin"]) == 1
    # Running the job again can never publish a second time.
    execute_job(db, j.id)
    assert len(SANDBOX.posts["linkedin"]) == 1


def test_uncertain_outcome_never_blindly_retried(client, auth, db):
    SANDBOX.inject("linkedin", "server_error")
    _, _, job = _scheduled_job(client, auth)
    j = db.get(PublishingJob, uuid.UUID(job["id"]))
    db.refresh(j)
    assert j.status == "outcome_unknown"  # 5xx after send → reconcile first
    res = reconcile_job(db, j.id, grace=timedelta(0))
    assert res["action"] == "requeued_after_verification"
    execute_job(db, j.id)
    db.refresh(j)
    assert j.status == "published" and len(SANDBOX.posts["linkedin"]) == 1


def test_transient_error_before_send_retries_with_backoff(client, auth, db):
    SANDBOX.inject("linkedin", "timeout_before_send")
    _, _, job = _scheduled_job(client, auth)
    j = db.get(PublishingJob, uuid.UUID(job["id"]))
    db.refresh(j)
    assert j.status == "scheduled" and j.next_attempt_at is not None and j.attempt_count == 1
    execute_job(db, j.id, now=j.next_attempt_at + timedelta(seconds=1))
    db.refresh(j)
    assert j.status == "published"


def test_rate_limit_reschedules(client, auth, db):
    SANDBOX.inject("linkedin", "rate_limit")
    _, _, job = _scheduled_job(client, auth)
    j = db.get(PublishingJob, uuid.UUID(job["id"]))
    db.refresh(j)
    assert j.status == "scheduled" and j.last_error_category == "rate_limited"


def test_revoked_permissions_block_publishing(client, auth, db):
    SANDBOX.inject("linkedin", "auth")
    _, acct, job = _scheduled_job(client, auth)
    j = db.get(PublishingJob, uuid.UUID(job["id"]))
    db.refresh(j)
    assert j.status == "failed" and j.last_error_category == "auth"
    a = db.get(ConnectedAccount, uuid.UUID(acct["id"]))
    db.refresh(a)
    assert a.authorization_status == "revoked"
    notes = client.get("/api/v1/notifications", headers=auth).json()
    assert any(n["type"] == "publishing_failure" for n in notes)


def test_emergency_pause_blocks_queued_jobs_in_worker(client, auth, db):
    """§16.5-13: queued jobs can't bypass pause — enforced in the worker, not just the UI."""
    _, _, job = _scheduled_job(client, auth, future=True)
    client.post("/api/v1/publishing/pause", headers=auth, json={"paused": True})
    j = db.get(PublishingJob, uuid.UUID(job["id"]))
    execute_job(db, j.id, now=datetime.now(UTC) + timedelta(hours=2))
    db.refresh(j)
    assert j.status == "scheduled" and j.last_error_code == "paused" and SANDBOX.posts["linkedin"] == []
    client.post("/api/v1/publishing/pause", headers=auth, json={"paused": False})
    execute_job(db, j.id, now=datetime.now(UTC) + timedelta(hours=2))
    db.refresh(j)
    assert j.status == "published"


def test_platform_pause_and_integration_pause(client, auth, db):
    _, _, job = _scheduled_job(client, auth, future=True)
    client.post("/api/v1/publishing/pause", headers=auth, json={"paused": True, "platform": "linkedin"})
    j = db.get(PublishingJob, uuid.UUID(job["id"]))
    execute_job(db, j.id, now=datetime.now(UTC) + timedelta(hours=2))
    db.refresh(j)
    assert j.status == "scheduled" and "linkedin" in j.last_error_message


def test_content_change_after_scheduling_blocks_worker(client, auth, db):
    d, _, job = _scheduled_job(client, auth, future=True)
    draft = db.get(Draft, uuid.UUID(d["id"]))
    draft.content_hash = content_hash("tampered")  # simulate out-of-band change
    db.commit()
    j = db.get(PublishingJob, uuid.UUID(job["id"]))
    execute_job(db, j.id, now=datetime.now(UTC) + timedelta(hours=2))
    db.refresh(j)
    assert j.status == "blocked" and j.last_error_code == "content_changed"


def test_cancel_schedule_and_reschedule(client, auth):
    d, acct, job = _scheduled_job(client, auth, future=True)
    r = client.post(f"/api/v1/drafts/{d['id']}/cancel", headers=auth, json={"scope": "schedule"}).json()
    assert r["jobs_cancelled"] == 1
    assert client.get(f"/api/v1/drafts/{d['id']}", headers=auth).json()["status"] == "approved"
    later = (datetime.now(UTC) + timedelta(days=3)).isoformat()
    s = client.post(f"/api/v1/drafts/{d['id']}/schedule", headers=auth,
                    json={"connected_account_id": acct["id"], "scheduled_at": later})
    assert s.json()["job"]["id"] == job["id"]  # same idempotent job identity reused


def test_stale_lease_becomes_uncertain_not_retried(client, auth, db):
    _, _, job = _scheduled_job(client, auth, future=True)
    j = db.get(PublishingJob, uuid.UUID(job["id"]))
    j.status, j.lease_expires_at = "publishing", datetime.now(UTC) - timedelta(minutes=1)
    db.commit()
    assert recover_stale_leases(db) == 1
    db.refresh(j)
    assert j.status == "outcome_unknown"


def test_x_thread_publishing(client, auth):
    _, _, job = _scheduled_job(client, auth, "x")
    assert len(SANDBOX.posts["x"]) >= 1


def test_manual_copy_fallback(client, auth):
    d = make_draft(client, auth, "facebook")
    copy = client.get(f"/api/v1/drafts/{d['id']}/manual-copy", headers=auth).json()
    assert copy["text"] and "instructions" in copy
    assert client.post(f"/api/v1/drafts/{d['id']}/mark-published", headers=auth, json={}).status_code == 422
    approve(client, auth, d)
    r = client.post(f"/api/v1/drafts/{d['id']}/mark-published", headers=auth,
                    json={"external_url": "https://facebook.com/post/1"})
    assert r.status_code == 200 and r.json()["status"] == "published"


# ---------------------------------------------------------------- auto-publish -------------------
def _enable_auto(client, auth, categories):
    client.post("/api/v1/onboarding/complete", headers=auth)
    return client.put("/api/v1/publishing/policy", headers=auth, json={
        "mode": "conditional", "auto_publish_enabled": True, "auto_platforms": ["linkedin"],
        "auto_categories": categories})


def test_auto_publish_cannot_be_enabled_during_onboarding(client, auth):
    r = client.put("/api/v1/publishing/policy", headers=auth, json={
        "mode": "conditional", "auto_publish_enabled": True, "auto_platforms": ["linkedin"]})
    assert r.status_code == 422 and r.json()["error"]["code"] == "onboarding_incomplete"


def test_ineligible_posts_never_reach_auto_queue(client, auth, db):
    connect(client, auth)
    onboard(client, auth)
    assert _enable_auto(client, auth, ["explainer", "tutorial", "analysis", "discussion"]).status_code == 200
    client.post("/api/v1/topics/discover", headers=auth)
    topic = client.get("/api/v1/topics", headers=auth).json()[0]
    drafts = client.post("/api/v1/drafts", headers=auth, json={"topic_id": topic["id"], "platforms": ["linkedin"]}).json()
    # Sample-data research is uncertain → mandatory human review → never auto-queued.
    assert all(d["status"] == "needs_review" for d in drafts)
    assert client.get("/api/v1/publishing/jobs", headers=auth).json() == []


def test_eligible_low_risk_post_auto_publishes_only_when_all_checks_pass(client, auth, db):
    from app.models.user import User
    from app.policy.publishing_rules import auto_publish_eligibility
    from app.publishing.scheduler import try_auto_queue

    acct = connect(client, auth)
    d = make_draft(client, auth)
    user = db.scalars(select(User)).first()
    draft = db.get(Draft, uuid.UUID(d["id"]))
    # Construct a genuinely low-risk, fully validated draft.
    draft.risk_level, draft.risk_flags, draft.verification_status = "low", [], "passed"
    draft.approval_requirement, draft.category, draft.status = "auto_eligible", "tutorial", "draft"
    draft.last_validated_hash = draft.content_hash
    db.commit()
    a = db.get(ConnectedAccount, uuid.UUID(acct["id"]))
    elig = auto_publish_eligibility(db, user, draft, a)
    assert not elig.eligible and "auto_publishing_enabled" in elig.reasons  # OFF by default
    _enable_auto(client, auth, ["tutorial"])
    db.expire_all()
    elig = auto_publish_eligibility(db, user, draft, a)
    assert elig.eligible, elig.reasons
    assert try_auto_queue(db, user, draft) is True
    db.commit()
    jobs = client.get("/api/v1/publishing/jobs", headers=auth).json()
    assert jobs and jobs[0]["trigger"] == "auto"


@pytest.mark.parametrize("mutation,reason", [
    (lambda d: setattr(d, "risk_level", "medium"), "no_unresolved_high_risk"),
    (lambda d: setattr(d, "category", "personal_lesson"), "category_enabled_for_auto"),
    (lambda d: setattr(d, "last_validated_hash", "stale"), "content_unchanged_since_validation"),
    (lambda d: setattr(d, "verification_status", "warnings"), "passes_quality_checks"),
    (lambda d: setattr(d, "approval_requirement", "manual_required"), "no_mandatory_approval_rule"),
])
def test_each_eligibility_rule_blocks(client, auth, db, mutation, reason):
    from app.models.user import User
    from app.policy.publishing_rules import auto_publish_eligibility

    acct = connect(client, auth)
    d = make_draft(client, auth)
    _enable_auto(client, auth, ["tutorial"])
    user = db.scalars(select(User)).first()
    draft = db.get(Draft, uuid.UUID(d["id"]))
    draft.risk_level, draft.risk_flags, draft.verification_status = "low", [], "passed"
    draft.approval_requirement, draft.category = "auto_eligible", "tutorial"
    draft.last_validated_hash = draft.content_hash
    mutation(draft)
    a = db.get(ConnectedAccount, uuid.UUID(acct["id"]))
    elig = auto_publish_eligibility(db, user, draft, a)
    assert not elig.eligible and reason in elig.reasons


def test_policy_change_invalidates_auto_approval(client, auth, db):
    from app.models.user import User
    from app.policy.approval_rules import valid_approval
    from app.publishing.scheduler import try_auto_queue

    acct = connect(client, auth)
    d = make_draft(client, auth)
    _enable_auto(client, auth, ["tutorial"])
    user = db.scalars(select(User)).first()
    draft = db.get(Draft, uuid.UUID(d["id"]))
    draft.risk_level, draft.risk_flags, draft.verification_status = "low", [], "passed"
    draft.approval_requirement, draft.category, draft.status = "auto_eligible", "tutorial", "draft"
    draft.last_validated_hash = draft.content_hash
    db.commit()
    assert try_auto_queue(db, user, draft)
    db.commit()
    a = db.get(ConnectedAccount, uuid.UUID(acct["id"]))
    assert valid_approval(db, draft, a) is not None
    client.put("/api/v1/publishing/policy", headers=auth, json={"max_auto_risk": "low"})
    db.expire_all()
    assert valid_approval(db, db.get(Draft, draft.id), a) is None


def test_dashboard_shows_automation_and_pause(client, auth):
    dash = client.get("/api/v1/dashboard", headers=auth).json()
    assert dash["automation"]["auto_publish_enabled"] is False
    client.post("/api/v1/publishing/pause", headers=auth, json={"paused": True})
    assert client.get("/api/v1/dashboard", headers=auth).json()["automation"]["publishing_paused"] is True


def test_audit_trail_records_policy_decisions(client, auth):
    _scheduled_job(client, auth)
    events = {e["event_type"] for e in client.get("/api/v1/audit", headers=auth).json()}
    assert {"draft.approved", "publishing.scheduled", "publishing.published", "integration.connected"} <= events
    blob = client.get("/api/v1/audit", headers=auth).text
    assert "li-sandbox" not in blob


def test_users_bring_their_own_developer_app_credentials(client, auth, db, monkeypatch):
    import httpx

    from app.integrations import base
    from app.integrations.sandbox import sandbox_transport
    from tests.conftest import register_and_login

    url = "/api/v1/integrations/linkedin/app-credentials"
    weak = client.put(url, headers=auth, json={"client_id": "abc"})
    assert weak.status_code == 422  # LinkedIn apps need their secret
    assert client.put(url, headers=auth, json={"client_id": "86my-client-id", "client_secret": "s3cret-value-xyz"}).status_code == 200
    stored = db.scalars(select(SecretRecord).where(SecretRecord.purpose == "app_credentials:linkedin")).one()
    assert "86my-client-id" not in stored.ciphertext and "s3cret" not in stored.ciphertext  # encrypted at rest
    listing = client.get("/api/v1/integrations", headers=auth)
    li = next(p for p in listing.json()["platforms"] if p["platform"] == "linkedin")
    assert li["own_app"] == {"configured": True, "client_id_hint": "86m…-id", "has_secret": True}
    assert li["mode"] == "live" and li["redirect_uri"].endswith("/api/v1/integrations/linkedin/callback")
    assert "s3cret" not in listing.text and "86my-client-id" not in listing.text  # never echoed back

    # Connecting now goes to LinkedIn itself with the user's own app, even though the server runs in sandbox mode.
    start = client.post("/api/v1/integrations/linkedin/connect", headers=auth).json()
    assert start["own_app"] is True and start["sandbox"] is False
    assert start["authorization_url"].startswith("https://www.linkedin.com/oauth/v2/authorization")
    assert "client_id=86my-client-id" in start["authorization_url"]

    sent: list[httpx.Request] = []
    inner = sandbox_transport()

    def recording(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return inner.handle_request(request)

    original = base.SocialAdapter.__init__

    def live_but_offline(self, transport=None, **kw):  # live code path, simulator network
        original(self, transport or httpx.MockTransport(recording), **kw)

    monkeypatch.setattr(base.SocialAdapter, "__init__", live_but_offline)
    state = parse_qs(urlparse(start["authorization_url"]).query)["state"][0]
    client.get("/api/v1/integrations/linkedin/callback", params={"code": "c0de", "state": state}, follow_redirects=False)
    token_call = next(r for r in sent if r.url.path.endswith("/accessToken"))
    assert b"client_id=86my-client-id" in token_call.content and b"client_secret=s3cret-value-xyz" in token_call.content
    acct = db.scalars(select(ConnectedAccount).where(ConnectedAccount.platform == "linkedin")).one()
    assert acct.is_sandbox is False  # a real connection, owned by this user

    # Another user is unaffected: no credentials of their own, so they get the operator's mode (sandbox here).
    other = register_and_login(client, email="other@example.com")
    theirs = client.post("/api/v1/integrations/linkedin/connect", headers=other).json()
    assert theirs["own_app"] is False and theirs["sandbox"] is True

    assert client.delete(url, headers=auth).status_code == 200
    assert client.delete(url, headers=auth).status_code == 404


def test_own_app_accounts_are_not_blocked_by_operator_flags():
    from app.policy.publishing_rules import platform_enabled_by_config

    assert platform_enabled_by_config("linkedin", own_app=True)
