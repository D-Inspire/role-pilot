"""Choosing who an application is emailed to (PRD v1.2 Phase 2, MAIL-001…004). Nothing is sent in this phase."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select

from app.core.errors import ValidationFailed
from app.mail import recipients as rx
from app.models.applications import Application, ApplicationConfirmation, ApplicationEvent
from app.models.jobs import JobListing
from tests.test_applications_commands import complete_package
from tests.test_jobs import setup_jobs
from tests.test_link_import import DESCRIPTION, POSTING, html, jsonld_page

CONTACT = "<p>To apply, send your CV to careers@acmepay.example or reach the team at hr [at] acmepay [dot] example.</p>"


def import_job(client, auth, serve, url="https://careers.acmepay.example/jobs/1", description=DESCRIPTION + CONTACT,
               **posting):
    serve({url: html(jsonld_page(dict(POSTING, description=description, **posting)))})
    r = client.post("/api/v1/jobs/import-link", headers=auth, json={"url": url})
    assert r.status_code == 201, r.text
    out = r.json()
    out["job_uuid"], out["app_uuid"] = uuid.UUID(out["job_id"]), uuid.UUID(out["application_id"])
    return out


# ---------------------------------------------------------------- unit: finding & validating ----
def test_find_candidates_patterns_only():
    text = ("Email jobs@acme.example. Our logo is logo@2x.png. Write to Jane.Doe+hiring@Acme.Example, or "
            "talent (at) acme (dot) example. Replies from noreply@acme.example are automatic. jobs@acme.example again.")
    found = rx.find_candidates(text, "mailto:apply@acme.example?subject=Engineer")
    emails = [(c.email, c.source, c.obfuscated) for c in found]
    assert emails[0] == ("apply@acme.example", "source_field", False)  # the job's own apply link first
    assert ("jobs@acme.example", "extracted", False) in emails
    assert ("Jane.Doe+hiring@acme.example", "extracted", False) in emails  # domain lower-cased, local part kept
    assert ("talent@acme.example", "extracted", True) in emails
    assert not any("png" in e or "noreply" in e for e, _, _ in emails)
    assert len([e for e, _, _ in emails if e == "jobs@acme.example"]) == 1
    assert "Email jobs@acme.example" in next(c for c in found if c.email == "jobs@acme.example").excerpt


def test_best_candidate_prefers_apply_link_then_hiring_mailbox():
    assert rx.best_candidate(rx.find_candidates("ceo@a.example and careers@a.example", None)).email == "careers@a.example"
    assert rx.best_candidate(rx.find_candidates("ceo@a.example and cto@a.example", None)) is None  # ambiguous
    assert rx.best_candidate(rx.find_candidates("only@a.example", None)).email == "only@a.example"


@pytest.mark.parametrize("bad", ["jobs@acme.example\r\nBcc: spy@evil.example", "a@acme.example, b@acme.example",
                                 "not-an-email", "", "Acme <jobs@acme.example>", "noreply@acme.example",
                                 "do-not-reply@acme.example"])
def test_normalize_rejects_unsafe_or_useless(bad):
    with pytest.raises(ValidationFailed):
        rx.normalize(bad)


def test_normalize_lowercases_domain():
    assert rx.normalize("  Jobs@ACME.Example ") == "Jobs@acme.example"


def test_signals():
    def codes(email, **kw):
        base = {"employer_name": "Acme", "employer_domain": "acme.co.uk", "other_domains": [], "listing_risk": "low",
                "in_job_text": True}
        return {s.code: s.severity for s in rx.signals(email, **{**base, **kw})}

    assert codes("jobs@careers.acme.co.uk") == {}  # same organisation, different subdomain
    assert codes("acme.hiring@gmail.com") == {"free_mail": "warning"}
    assert codes("jobs@acme-careers.example") == {"domain_mismatch": "warning"}
    assert codes("jobs@acme.co.uk", listing_risk="high", in_job_text=False) == {"listing_high_risk": "high",
                                                                               "not_in_job_post": "info"}


# ---------------------------------------------------------------- API -------------------------------
def test_listing_stores_contact_and_candidates_are_offered(client, auth, serve, db):
    setup_jobs(client, auth)
    out = import_job(client, auth, serve)
    listing = db.get(JobListing, out["job_uuid"])
    assert (listing.contact_email, listing.contact_email_source) == ("careers@acmepay.example", "extracted")
    job = client.get(f"/api/v1/jobs/{out['job_id']}", headers=auth).json()
    assert job["listing"]["contact_email"] == "careers@acmepay.example"

    info = client.get(f"/api/v1/applications/{out['application_id']}/recipient-candidates", headers=auth).json()
    assert info["recipient_email"] is None and info["editable"] is True  # the user always chooses
    assert info["suggested"] == "careers@acmepay.example"
    by_email = {c["email"]: c for c in info["candidates"]}
    assert set(by_email) == {"careers@acmepay.example", "hr@acmepay.example"}
    assert by_email["hr@acmepay.example"]["obfuscated"] is True
    assert by_email["careers@acmepay.example"]["signals"] == []  # matches the employer's own domain


def test_set_change_and_clear_recipient(client, auth, serve, db):
    setup_jobs(client, auth)
    out = import_job(client, auth, serve)
    path = f"/api/v1/applications/{out['application_id']}/email"
    r = client.patch(path, headers=auth, json={"recipient_email": "careers@acmepay.example"}).json()
    assert (r["recipient_email"], r["recipient_source"], r["signals"]) == ("careers@acmepay.example", "extracted", [])

    r = client.patch(path, headers=auth, json={"recipient_email": "Acme.Recruiter@GMAIL.com"}).json()
    assert r["recipient_email"] == "Acme.Recruiter@gmail.com" and r["recipient_source"] == "user"
    assert {s["code"] for s in r["signals"]} == {"free_mail", "not_in_job_post"}
    app = client.get(f"/api/v1/applications/{out['application_id']}", headers=auth).json()
    assert app["recipient_email"] == "Acme.Recruiter@gmail.com" and app["submitted_at"] is None

    bad = client.patch(path, headers=auth, json={"recipient_email": "x@acme.example\nBcc: y@evil.example"})
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "invalid_recipient"
    assert client.patch(path, headers=auth, json={"recipient_email": None}).json()["recipient_email"] is None

    events = db.scalars(select(ApplicationEvent).where(ApplicationEvent.application_id == out["app_uuid"])).all()
    meta = " ".join(str(e.event_metadata_redacted) for e in events)
    assert "gmail.com" in meta and "Acme.Recruiter" not in meta  # only the domain is recorded


def test_changing_recipient_invalidates_confirmation(client, auth, serve, db):
    setup_jobs(client, auth)
    out = import_job(client, auth, serve)
    app_id = out["application_id"]
    app_uuid = out["app_uuid"]
    client.patch(f"/api/v1/applications/{app_id}/email", headers=auth, json={"recipient_email": "careers@acmepay.example"})
    complete_package(client, auth, app_id)
    conf = client.post(f"/api/v1/applications/{app_id}/request-confirmation", headers=auth)
    assert conf.status_code == 200, conf.text
    client.patch(f"/api/v1/applications/{app_id}/email", headers=auth, json={"recipient_email": "hr@acmepay.example"})
    c = db.scalar(select(ApplicationConfirmation).where(ApplicationConfirmation.application_id == app_uuid))
    db.refresh(c)
    assert c.invalidated_at is not None and c.invalidation_reason == "recipient changed"
    # Setting the same address again is a no-op, not another invalidation.
    events_before = len(db.scalars(select(ApplicationEvent).where(ApplicationEvent.application_id == app_uuid)).all())
    client.patch(f"/api/v1/applications/{app_id}/email", headers=auth, json={"recipient_email": "hr@acmepay.example"})
    assert len(db.scalars(select(ApplicationEvent).where(ApplicationEvent.application_id == app_uuid)).all()) == events_before


def test_recipient_locked_after_submission_and_owner_only(client, auth, serve, db):
    from tests.conftest import register_and_login

    setup_jobs(client, auth)
    out = import_job(client, auth, serve)
    path = f"/api/v1/applications/{out['application_id']}/email"
    other = register_and_login(client, "member@example.com")
    assert client.patch(path, headers=other, json={"recipient_email": "x@acmepay.example"}).status_code == 404
    assert client.get(f"/api/v1/applications/{out['application_id']}/recipient-candidates",
                      headers=other).status_code == 404
    app = db.get(Application, out["app_uuid"])
    app.state = "submitted"
    db.commit()
    r = client.patch(path, headers=auth, json={"recipient_email": "careers@acmepay.example"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "recipient_locked"
    info = client.get(f"/api/v1/applications/{out['application_id']}/recipient-candidates", headers=auth).json()
    assert info["editable"] is False


def test_high_risk_listing_flags_every_candidate(client, auth, serve):
    setup_jobs(client, auth)
    scam = ("<p>Pay a $200 equipment fee upfront via crypto before your interview. Training fee required. "
            "Send your CV and bank details to recruit.acmepay@gmail.com today.</p>")
    serve({"https://scam.example/job": html(jsonld_page(dict(POSTING, description=DESCRIPTION + scam)))})
    r = client.post("/api/v1/jobs/import-link", headers=auth,
                    json={"url": "https://scam.example/job", "acknowledge_risk": True}).json()
    info = client.get(f"/api/v1/applications/{r['application_id']}/recipient-candidates", headers=auth).json()
    sig = {s["code"] for s in info["candidates"][0]["signals"]}
    assert "free_mail" in sig
