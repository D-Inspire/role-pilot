"""Step 10, 17, 18: analytics, security suite (§16.4, §B.11.2) and the E2E acceptance suites
(§16.5, §B.11.3) executed as single sequential scenarios."""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.analytics.metrics import collect_metrics
from app.integrations.sandbox import SANDBOX
from app.models.knowledge import KnowledgeChunk
from app.models.publishing import PublishingJob
from app.models.system import AuditEvent, Notification
from app.notifications.service import push_payload
from tests.conftest import register_and_login, upload
from tests.test_applications_commands import RESUME, complete_package, confirm_body
from tests.test_jobs import jobs_by_title, run_search
from tests.test_policy_publishing import approve, connect


# ---------------------------------------------------------------- analytics -----------------------
def test_metrics_collected_only_where_supported_and_attributed(client, auth, db):
    from tests.test_policy_publishing import _scheduled_job

    _scheduled_job(client, auth, "facebook")
    stored = collect_metrics(db)
    assert stored > 0  # Facebook Graph exposes reactions/comments/shares
    ov = client.get("/api/v1/analytics/overview", headers=auth).json()
    assert ov["publishing"]["published"] == 1 and ov["performance"]["posts_with_metrics"] == 1
    assert "association, not causation" in ov["performance"]["note"]
    assert ov["recommendations"] and ov["costs"]["provider"] == "local"
    q = client.get("/api/v1/analytics/quality", headers=auth).json()
    assert q["drafts"] >= 1 and "personal_claim_integrity" in q["checks"]


def test_linkedin_metrics_not_collected_without_permission(client, auth, db):
    from tests.test_policy_publishing import _scheduled_job

    _scheduled_job(client, auth, "linkedin")
    assert collect_metrics(db) == 0


# ---------------------------------------------------------------- security ------------------------
def test_unauthenticated_access_denied_everywhere(client):
    from app.main import app

    checked = 0
    for path, ops in app.openapi()["paths"].items():
        if not path.startswith("/api/v1"):
            continue
        if any(p in path for p in ("/auth/register", "/auth/login", "/auth/refresh")):
            continue
        concrete = path
        for param in ("{" + p.split("}")[0] + "}" for p in path.split("{")[1:]):
            concrete = concrete.replace(param, str(uuid.uuid4()) if "id" in param else "linkedin")
        for m in ops:
            r = client.request(m.upper(), concrete)
            assert r.status_code in (401, 422), f"{m} {path} -> {r.status_code}"
            checked += 1
    assert checked > 80


def test_cross_user_draft_and_job_access(client, auth):
    from tests.test_policy_publishing import make_draft

    d = make_draft(client, auth)
    other = register_and_login(client, "mallory@example.com")
    for method, path, body in (("GET", f"/api/v1/drafts/{d['id']}", None),
                               ("PATCH", f"/api/v1/drafts/{d['id']}", {"content": "pwned"}),
                               ("POST", f"/api/v1/drafts/{d['id']}/approve", {"revision": 1}),
                               ("POST", f"/api/v1/drafts/{d['id']}/schedule",
                                {"connected_account_id": str(uuid.uuid4())})):
        assert client.request(method, path, headers=other, json=body).status_code == 404


def test_cannot_schedule_to_another_users_account(client, auth):
    from tests.test_policy_publishing import make_draft

    d = make_draft(client, auth)
    approve(client, auth, d)
    other = register_and_login(client, "trudy@example.com")
    foreign = connect(client, other)
    r = client.post(f"/api/v1/drafts/{d['id']}/schedule", headers=auth, json={"connected_account_id": foreign["id"]})
    assert r.status_code == 404


def test_secrets_never_in_logs_audit_or_notifications(client, auth, db, caplog):
    caplog.set_level(logging.INFO)
    upload(client, auth, "chatgpt_conversations.json")
    connect(client, auth)
    client.put("/api/v1/profile/facts", headers=auth, json={"fact_key": "phone", "value": "+2348012345678"})
    blob = caplog.text + " ".join(str(e.event_metadata) for e in db.scalars(select(AuditEvent)))
    blob += " ".join(f"{n.title} {n.body}" for n in db.scalars(select(Notification)))
    for secret in ("hunter2", "sk-test-1234567890abcdefgh", "li-sandbox", "+2348012345678", "correct-horse"):
        assert secret not in blob, secret


def test_push_payload_contains_no_sensitive_content(db):
    n = Notification(id=uuid.uuid4(), user_id=uuid.uuid4(), type="package_ready", title="Package ready for J-1",
                     body="Cover letter: Dear team, I have 5 years...", dedup_key="x", resource_type="application",
                     resource_id="abc", deep_link="/applications/abc", item_status="new")
    payload = push_payload(n)
    assert set(payload) == {"notification_id", "type", "title", "resource_type", "resource_id", "deep_link",
                            "item_status"}
    assert "Cover letter" not in str(payload)


def test_deleting_source_data_removes_embeddings(client, auth, db):
    upload(client, auth, "claude_conversations.json")
    assert db.scalars(select(KnowledgeChunk)).all()
    convs = client.get("/api/v1/conversations", headers=auth).json()
    client.post("/api/v1/conversations/delete", headers=auth,
                json={"conversation_ids": [c["id"] for c in convs], "confirm": True})
    assert db.scalars(select(KnowledgeChunk)).all() == []
    r = client.post("/api/v1/privacy/delete-derived?confirm=true", headers=auth).json()
    assert "profile_claims" in r["deleted"]
    assert client.get("/api/v1/privacy/summary", headers=auth).json()["stored"]["conversations"] == 0


def test_oversized_upload_rejected(client, auth, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "max_upload_mb", 1)
    r = client.post("/api/v1/imports", headers=auth, files={"file": ("export.zip", b"0" * (1024 * 1024 + 10))})
    assert r.status_code == 413


def test_html_and_script_payloads_sanitised(client, auth):
    from tests.test_jobs import setup_jobs

    setup_jobs(client, auth)
    r = client.post("/api/v1/jobs/manual", headers=auth, json={
        "url": "https://93.184.216.34/job", "title": "<script>alert(1)</script>Engineer",
        "text": "<img src=x onerror=alert(1)> Requirements:\n- React"})
    # DNS resolution of a literal IP still passes validation; content is stored sanitised.
    assert r.status_code == 201, r.text
    listing = r.json()["listing"]
    detail = client.get(f"/api/v1/jobs/{listing['id']}", headers=auth).json()
    assert "<script" not in detail["description_text"] and "onerror" not in detail["description_text"]


# ---------------------------------------------------------------- E2E §16.5 -----------------------
def test_e2e_publishing_acceptance(client, auth, db):
    # 1-2 import both exports
    a = upload(client, auth, "chatgpt_conversations.json")
    b = upload(client, auth, "claude_conversations.json")
    assert a["new_message_count"] > 0 and b["new_message_count"] > 0
    # 3 exclude a private conversation
    convs = client.get("/api/v1/conversations", headers=auth).json()
    private = next(c for c in convs if c["title"] == "Personal: doctor visit")
    client.patch(f"/api/v1/conversations/{private['id']}", headers=auth, json={"privacy_status": "excluded"})
    # 4 evidence-backed profile
    profile = client.post("/api/v1/profile/analyze", headers=auth).json()
    assert all(c["evidence_references"] or c["verification_status"] == "hypothesis" for c in profile["claims"])
    assert not any(e.get("conversation_id") == private["id"] for c in profile["claims"] for e in c["evidence_references"])
    # 5 correct an incorrect claim
    wrong = next(c for c in profile["claims"] if c["claim_type"] == "unsupported_assumption")
    client.patch(f"/api/v1/profile/claims/{wrong['id']}", headers=auth, json={"action": "reject"})
    for p in profile["pillars"]:
        client.patch(f"/api/v1/profile/pillars/{p['id']}", headers=auth, json={"action": "approve"})
    # 6 discover & rank topics
    assert client.post("/api/v1/topics/discover", headers=auth).json()["created"] > 0
    topics = client.get("/api/v1/topics", headers=auth).json()
    # 7 platform-specific drafts with sources
    drafts = client.post("/api/v1/drafts", headers=auth, json={"topic_id": topics[0]["id"],
                                                              "platforms": ["linkedin", "x"]}).json()
    assert all(d["source_references"] for d in drafts)
    li = next(d for d in drafts if d["platform"] == "linkedin")
    # 8 sensitive/flagged draft requires approval (cannot schedule unapproved)
    acct = connect(client, auth)
    assert client.post(f"/api/v1/drafts/{li['id']}/schedule", headers=auth,
                       json={"connected_account_id": acct["id"]}).status_code == 422
    # 9 auto queue only when policy enabled — default OFF, nothing queued
    assert client.get("/api/v1/publishing/jobs", headers=auth).json() == []
    # 10-12 publish via authorized (sandbox) account, survive a timeout without duplicates
    SANDBOX.inject("linkedin", "timeout_after_send")
    assert approve(client, auth, li, acct["id"]).status_code == 200
    client.post(f"/api/v1/drafts/{li['id']}/schedule", headers=auth, json={"connected_account_id": acct["id"]})
    job = client.get("/api/v1/publishing/jobs", headers=auth).json()[0]
    assert job["status"] == "published" and len(SANDBOX.posts["linkedin"]) == 1
    # 13 pause automation; queued jobs cannot bypass
    x = next(d for d in drafts if d["platform"] == "x")
    xacct = connect(client, auth, "x")
    approve(client, auth, x, xacct["id"])
    client.post(f"/api/v1/drafts/{x['id']}/schedule", headers=auth, json={
        "connected_account_id": xacct["id"], "scheduled_at": (datetime.now(UTC) + timedelta(hours=1)).isoformat()})
    client.post("/api/v1/publishing/pause", headers=auth, json={"paused": True})
    from app.publishing.worker import execute_job

    xjob = db.scalar(select(PublishingJob).where(PublishingJob.platform == "x"))
    execute_job(db, xjob.id, now=datetime.now(UTC) + timedelta(hours=2))
    db.refresh(xjob)
    assert xjob.status == "scheduled" and SANDBOX.posts["x"] == []
    # 14 delete selected source data → derived data & embeddings removed
    client.post("/api/v1/conversations/delete", headers=auth,
                json={"conversation_ids": [c["id"] for c in convs if "React" in c["title"]], "confirm": True})
    remaining = client.get("/api/v1/profile", headers=auth).json()
    react_ids = {c["id"] for c in convs if "React" in c["title"]}
    assert not any(e.get("conversation_id") in react_ids for c in remaining["claims"] for e in c["evidence_references"])


# ---------------------------------------------------------------- E2E §B.11.3 ---------------------
def test_e2e_jobs_acceptance(client, auth, db):
    from tests.conftest import onboard

    # 1 profile-derived skills + hard filters
    onboard(client, auth)
    client.put("/api/v1/jobs/preferences", headers=auth, json={"user_country": "Nigeria", "notify_min_score": 30})
    client.post("/api/v1/assets", headers=auth, files={"file": ("cv.txt", RESUME)})
    for k, v in {"full_name": "Ada Tester", "email": "ada@example.com", "work_authorization": "Contractor, no visa needed",
                 "salary_expectation": "Within posted range"}.items():
        client.put("/api/v1/profile/facts", headers=auth, json={"fact_key": k, "value": v})
    prefs = client.post("/api/v1/jobs/preferences/refresh-skills", headers=auth).json()
    assert any(s["source"] == "cv" for s in prefs["job_skills"]) or prefs["job_skills"]
    # 2 manual search with links, eligibility evidence, freshness, explanations
    run_search(client, auth, ["engineer", "developer", "analyst", "react", "python"])
    jobs = jobs_by_title(client, auth, include_excluded=False)
    assert jobs and all(j["listing"]["canonical_url"].startswith("https://") and j["match"]["explanation"]
                        for j in jobs.values())
    # 3 scheduled runs on fixtures → no duplicate notifications
    before = len(client.get("/api/v1/notifications", headers=auth).json())
    run_search(client, auth, ["engineer", "developer", "analyst", "react", "python"])
    assert len(client.get("/api/v1/notifications", headers=auth).json()) == before
    # 4 command to exclude unpaid work persists & rescored
    cmd = client.post("/api/v1/commands", headers=auth, json={"text": "Exclude unpaid internships"}).json()
    client.post(f"/api/v1/commands/{cmd['command_id']}/execute", headers=auth)
    assert jobs_by_title(client, auth)["Frontend Intern (Unpaid)"]["match"]["hard_excluded"]
    # 5 prepare package; personal claims evidence-backed or flagged
    fe = next(v for t, v in jobs.items() if t.startswith("Senior Frontend"))
    app = client.post(f"/api/v1/jobs/{fe['listing']['id']}/prepare-application", headers=auth).json()
    pkg = client.get(f"/api/v1/applications/{app['id']}", headers=auth).json()["package"]
    assert not [i for i in pkg["claim_validation"] if i["severity"] == "high"]
    assert "[NEEDS YOUR INPUT" not in pkg["cover_letter_text"] + pkg["resume_text"]
    # 6 edit after review → prior confirmation invalid
    complete_package(client, auth, app["id"])
    s1 = client.post(f"/api/v1/applications/{app['id']}/request-confirmation", headers=auth).json()
    client.patch(f"/api/v1/applications/{app['id']}/package", headers=auth,
                 json={"cover_letter_text": client.get(f"/api/v1/applications/{app['id']}", headers=auth).json()[
                     "package"]["cover_letter_text"] + "\nP.S. Thanks!"})
    assert client.post(f"/api/v1/applications/{app['id']}/confirm-submit", headers=auth,
                       json=confirm_body(s1)).json()["error"]["code"] == "confirmation_invalidated"
    # 7 submit without confirmation → blocked
    assert client.post(f"/api/v1/applications/{app['id']}/confirm-submit", headers=auth, json={
        **confirm_body(s1), "confirmation_id": str(uuid.uuid4())}).status_code == 422
    # 8 confirm exact package → only that is submittable; 9 unsupported platform → manual handoff
    s2 = client.post(f"/api/v1/applications/{app['id']}/request-confirmation", headers=auth).json()
    out = client.post(f"/api/v1/applications/{app['id']}/confirm-submit", headers=auth, json=confirm_body(s2)).json()
    assert out["submission_mode"] == "manual_handoff"
    # 10 pause → nothing queued starts; in-flight reported
    rep = client.post("/api/v1/jobs/pause", headers=auth, json={"scope": "all", "paused": True}).json()
    assert rep["paused"] and "in_flight_not_cancellable" in rep
    # 11 delete a resume asset → access revoked
    asset = client.get("/api/v1/assets", headers=auth).json()[0]
    tok = client.post(f"/api/v1/assets/{asset['id']}/download-link", headers=auth).json()["token"]
    client.delete(f"/api/v1/assets/{asset['id']}?confirm=true", headers=auth)
    assert client.get("/api/v1/assets/download", params={"token": tok}).status_code == 404
