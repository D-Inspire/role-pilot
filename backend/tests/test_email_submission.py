"""Sending applications by email from the user's own mailbox (PRD v1.2 Phase 4, MAIL-007…018)."""

from __future__ import annotations

import base64
import email
import json
import uuid
from email import policy as email_policy

import httpx
import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.mail import oauth, smtp
from app.models.applications import Application
from app.models.mail import MailAccount, SentEmail
from tests.test_applications_commands import complete_package
from tests.test_jobs import setup_jobs
from tests.test_link_import import DESCRIPTION, POSTING, html, jsonld_page
from tests.test_mail_accounts import CLIENT_SECRET, FakeSMTP, Provider

CONTACT = "<p>To apply, email your CV to careers@acmepay.example.</p>"


class RecordingSMTP(FakeSMTP):
    outbox: list = []
    fail_send: Exception | None = None

    def send_message(self, msg, *a, **k):  # type: ignore[override]
        if RecordingSMTP.fail_send:
            raise RecordingSMTP.fail_send
        RecordingSMTP.outbox.append(msg)
        return {}


@pytest.fixture
def mail_on(monkeypatch: pytest.MonkeyPatch):
    RecordingSMTP.outbox, RecordingSMTP.fail_send, FakeSMTP.password = [], None, "good-app-password"
    RecordingSMTP.offers_tls = True
    monkeypatch.setattr(smtp, "smtp_factory", RecordingSMTP)
    monkeypatch.setattr(smtp, "smtp_ssl_factory", RecordingSMTP)
    monkeypatch.setattr(smtp, "resolve_hosts", False)
    monkeypatch.setattr(get_settings(), "email_submission_enabled", True)
    return RecordingSMTP


class Google(Provider):
    """Fake Google that also implements Gmail's messages.send."""

    def __init__(self) -> None:
        super().__init__()
        self.sent: list[bytes] = []
        self.send_status = 200

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if str(request.url) == "https://gmail.googleapis.com/gmail/v1/users/me/messages/send":
            self.calls.append(request)
            if self.send_status != 200:
                return httpx.Response(self.send_status)
            self.sent.append(base64.urlsafe_b64decode(json.loads(request.content)["raw"]))
            return httpx.Response(200, json={"id": "18c0ffee", "threadId": "t1"})
        return super().__call__(request)


@pytest.fixture
def google(monkeypatch: pytest.MonkeyPatch) -> Google:
    g = Google()
    monkeypatch.setattr(oauth, "transport", httpx.MockTransport(g))
    return g


def prepared_app(client, auth, serve, url="https://careers.acmepay.example/jobs/9", description=DESCRIPTION + CONTACT,
                 **posting):
    setup_jobs(client, auth)
    client.put("/api/v1/profile/applicant", headers=auth, json={"values": {"full_name": "Ada Tester",
                                                                           "email": "ada.tester@gmail.com"}})
    serve({url: html(jsonld_page(dict(POSTING, description=description, **posting)))})
    out = client.post("/api/v1/jobs/import-link", headers=auth, json={"url": url, "acknowledge_risk": True}).json()
    app_id = out["application_id"]
    complete_package(client, auth, app_id)
    return app_id


def connect_smtp(client, auth):
    r = client.post("/api/v1/mail-accounts/smtp", headers=auth, json={
        "email_address": "ada.tester@gmail.com", "display_name": "Ada Tester", "host": "smtp.gmail.com", "port": 587,
        "security": "starttls", "password": "good-app-password"})
    assert r.status_code == 201, r.text
    return r.json()


def choose_recipient(client, auth, app_id, email_addr="careers@acmepay.example"):
    r = client.patch(f"/api/v1/applications/{app_id}/email", headers=auth, json={"recipient_email": email_addr})
    assert r.status_code == 200, r.text


def confirm(client, auth, app_id, ack=False):
    s = client.post(f"/api/v1/applications/{app_id}/request-confirmation", headers=auth)
    assert s.status_code == 200, s.text
    s = s.json()
    body = {"confirmation_id": s["confirmation_id"], "challenge": s["challenge"], "job_id": s["job_id"],
            "package_hash": s["package_hash"], "destination_domain": s["destination_domain"],
            "attachments_hash": s["attachments_hash"], "acknowledge_warnings": ack}
    return s, client.post(f"/api/v1/applications/{app_id}/confirm-submit",
                          headers={**auth, "Idempotency-Key": uuid.uuid4().hex}, json=body)


# ---------------------------------------------------------------- happy path ------------------------------
def test_email_sent_from_users_mailbox_after_confirmation(client, auth, serve, mail_on, db):
    app_id = prepared_app(client, auth, serve)
    connect_smtp(client, auth)
    choose_recipient(client, auth, app_id)

    pv = client.get(f"/api/v1/applications/{app_id}/email-preview", headers=auth).json()
    assert pv["available"] is True and pv["email"]["to_address"] == "careers@acmepay.example"
    assert pv["email"]["subject"] == "Application for Senior Python Engineer — Ada Tester"
    assert pv["email"]["body"].startswith("Dear Acme Payments Hiring Team")  # no PDF letterhead in the email
    assert "--\nAda Tester\nada.tester@gmail.com" in pv["email"]["body"]
    assert mail_on.outbox == []  # previewing sends nothing

    summary, res = confirm(client, auth, app_id)
    assert summary["submission_mode"] == "email" and summary["destination_domain"] == "acmepay.example"
    assert summary["email"]["from_address"] == "ada.tester@gmail.com"
    assert "sends this email from your mailbox" in summary["notice"]
    assert res.status_code == 200, res.text
    assert res.json()["submission_mode"] == "email"

    assert len(mail_on.outbox) == 1
    msg = mail_on.outbox[0]
    assert msg["To"] == "careers@acmepay.example" and "ada.tester@gmail.com" in msg["From"]
    assert msg["Reply-To"] == "ada.tester@gmail.com" and msg["Message-ID"].startswith("<rp.app_")
    parts = list(msg.iter_attachments())
    assert len(parts) == 1 and parts[0].get_content_type() == "application/pdf"
    assert parts[0].get_content().startswith(b"%PDF") and parts[0].get_filename().endswith(".pdf")

    app = client.get(f"/api/v1/applications/{app_id}", headers=auth).json()
    assert app["state"] == "submitted" and app["submission_mode"] == "email" and app["outcome_status"] == "confirmed"

    sent = client.get("/api/v1/sent-emails", headers=auth).json()
    assert len(sent) == 1 and sent[0]["status"] == "sent" and sent[0]["employer"] == "Acme Payments"
    assert sent[0]["origin"] == "pasted_link" and sent[0]["to_address"] == "careers@acmepay.example"
    detail = client.get(f"/api/v1/sent-emails/{sent[0]['id']}", headers=auth).json()
    assert detail["body"] == pv["email"]["body"] and detail["message_id"] == msg["Message-ID"]
    link = client.post(f"/api/v1/sent-emails/{sent[0]['id']}/attachment-link", headers=auth).json()["url"]
    pdf = client.get(link)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    assert pdf.content == parts[0].get_content()  # exactly the file that was attached

    row = db.scalar(select(SentEmail))
    raw = db.connection().exec_driver_sql("SELECT body, to_address FROM sent_emails").fetchone()
    assert "Dear Acme" not in raw[0] and "careers@" not in raw[1]  # encrypted at rest
    assert row.recipient_domain == "acmepay.example"


def test_gmail_send_uses_the_api_with_the_users_token(client, auth, serve, mail_on, google, db):
    app_id = prepared_app(client, auth, serve)
    client.put("/api/v1/mail-accounts/apps/gmail", headers=auth,
               json={"client_id": "123.apps.googleusercontent.com", "client_secret": CLIENT_SECRET})
    from tests.test_mail_accounts import connect

    connect(client, auth)
    choose_recipient(client, auth, app_id)
    _, res = confirm(client, auth, app_id)
    assert res.status_code == 200, res.text
    sent = email.message_from_bytes(google.sent[0], policy=email_policy.default)
    assert sent["To"] == "careers@acmepay.example" and sent["From"].addresses[0].addr_spec == "ada.tester@gmail.com"
    send_call = next(c for c in google.calls if "messages/send" in str(c.url))
    assert send_call.headers["authorization"].startswith("Bearer ya29.")
    assert client.get(f"/api/v1/applications/{app_id}", headers=auth).json()["external_application_id"] == "18c0ffee"
    assert mail_on.outbox == []  # Gmail went through the API, not SMTP


# ---------------------------------------------------------------- when email doesn't apply ----------------
def test_without_flag_recipient_or_mailbox_it_stays_manual_handoff(client, auth, serve, mail_on, monkeypatch):
    app_id = prepared_app(client, auth, serve)
    reason = lambda: client.get(f"/api/v1/applications/{app_id}/email-preview", headers=auth).json()["reason"]  # noqa: E731
    assert "Choose who to email" in reason()
    choose_recipient(client, auth, app_id)
    assert "Connect a mailbox" in reason()
    acct = connect_smtp(client, auth)
    monkeypatch.setattr(get_settings(), "email_submission_enabled", False)
    assert "isn't switched on" in reason()
    summary, res = confirm(client, auth, app_id)
    assert summary["submission_mode"] == "manual_handoff" and summary["email"] is None
    assert res.json()["submission_mode"] == "manual_handoff" and mail_on.outbox == []
    assert acct["status"] == "connected"


def test_scam_listing_never_goes_by_email(client, auth, serve, mail_on):
    scam = "<p>Pay a $200 equipment fee upfront via crypto before your interview. Training fee required.</p>"
    app_id = prepared_app(client, auth, serve, url="https://scam.example/j", description=DESCRIPTION + CONTACT + scam)
    connect_smtp(client, auth)
    choose_recipient(client, auth, app_id)
    pv = client.get(f"/api/v1/applications/{app_id}/email-preview", headers=auth).json()
    assert pv["available"] is False and "scam" in pv["reason"]


# ---------------------------------------------------------------- the confirmation binds the exact email --
def test_changes_after_review_block_the_send(client, auth, serve, mail_on, db):
    app_id = prepared_app(client, auth, serve)
    connect_smtp(client, auth)
    choose_recipient(client, auth, app_id)
    # 1. Subject edited after the confirmation was requested → that confirmation is void.
    s = client.post(f"/api/v1/applications/{app_id}/request-confirmation", headers=auth).json()
    client.patch(f"/api/v1/applications/{app_id}/email", headers=auth, json={"email_subject": "Hello\r\nBcc: x@evil.example"})
    r = client.post(f"/api/v1/applications/{app_id}/confirm-submit", headers=auth, json={
        "confirmation_id": s["confirmation_id"], "challenge": s["challenge"], "job_id": s["job_id"],
        "package_hash": s["package_hash"], "destination_domain": s["destination_domain"],
        "attachments_hash": s["attachments_hash"], "acknowledge_warnings": False})
    assert r.status_code == 422 and r.json()["error"]["code"] == "confirmation_invalidated"
    pv = client.get(f"/api/v1/applications/{app_id}/email-preview", headers=auth).json()
    assert pv["email"]["subject"] == "Hello Bcc: x@evil.example"  # line breaks can't add headers
    # 2. Default mailbox switched after review → the bound sender no longer matches.
    s = client.post(f"/api/v1/applications/{app_id}/request-confirmation", headers=auth).json()
    first = db.scalar(select(MailAccount))
    first.is_default = False
    db.add(MailAccount(user_id=first.user_id, provider="smtp", email_address="ada@work.example", is_default=True,
                       smtp_host="smtp.work.example", smtp_port=587, smtp_security="starttls", status="connected"))
    db.commit()
    r = client.post(f"/api/v1/applications/{app_id}/confirm-submit", headers=auth, json={
        "confirmation_id": s["confirmation_id"], "challenge": s["challenge"], "job_id": s["job_id"],
        "package_hash": s["package_hash"], "destination_domain": s["destination_domain"],
        "attachments_hash": s["attachments_hash"], "acknowledge_warnings": False})
    assert r.status_code == 422 and r.json()["error"]["code"] == "email_changed", r.text
    assert mail_on.outbox == []


def test_risky_recipient_needs_acknowledgement(client, auth, serve, mail_on):
    app_id = prepared_app(client, auth, serve)
    connect_smtp(client, auth)
    choose_recipient(client, auth, app_id, "acme.hiring@gmail.com")
    summary, res = confirm(client, auth, app_id)
    assert "recipient_free_mail" in {w["code"] for w in summary["warnings"]}
    assert res.json()["error"]["code"] == "warnings_not_acknowledged" and mail_on.outbox == []
    _, res = confirm(client, auth, app_id, ack=True)
    assert res.status_code == 200 and len(mail_on.outbox) == 1


# ---------------------------------------------------------------- failures and unclear outcomes ----------
def test_rejected_password_needs_reconnect_and_nothing_is_marked_sent(client, auth, serve, mail_on, db):
    app_id = prepared_app(client, auth, serve)
    connect_smtp(client, auth)
    choose_recipient(client, auth, app_id)
    FakeSMTP.password = "rotated-elsewhere"  # the app password was revoked after connecting
    _, res = confirm(client, auth, app_id)
    app = client.get(f"/api/v1/applications/{app_id}", headers=auth).json()
    assert app["state"] == "ready_for_review" and app["last_error_code"] == "email_auth"
    assert "Not sent" in app["last_error_message"]
    assert db.scalar(select(MailAccount)).status == "expired"
    assert client.get("/api/v1/sent-emails", headers=auth).json()[0]["status"] == "failed"


def test_unclear_outcome_is_never_resent_and_the_user_decides(client, auth, serve, mail_on, google):
    import smtplib

    app_id = prepared_app(client, auth, serve)
    connect_smtp(client, auth)
    choose_recipient(client, auth, app_id)
    mail_on.fail_send = smtplib.SMTPServerDisconnected("connection dropped mid-DATA")
    _, res = confirm(client, auth, app_id)
    app = client.get(f"/api/v1/applications/{app_id}", headers=auth).json()
    assert app["state"] == "outcome_unknown" and "Check the Sent folder" in app["required_user_action"]
    assert client.get("/api/v1/sent-emails", headers=auth).json()[0]["status"] == "unclear"
    rec = client.post(f"/api/v1/applications/{app_id}/reconcile", headers=auth).json()
    assert rec["action"] == "check_sent_folder"
    # Another confirmation can't be requested while the outcome is unclear.
    assert client.post(f"/api/v1/applications/{app_id}/request-confirmation", headers=auth).status_code == 422

    mail_on.fail_send = None
    out = client.post(f"/api/v1/applications/{app_id}/email-outcome", headers=auth, json={"sent": False}).json()
    assert out["state"] == "ready_for_review"
    assert client.get("/api/v1/sent-emails", headers=auth).json()[0]["status"] == "failed"
    _, res = confirm(client, auth, app_id)  # the user reviews and sends it again
    assert res.status_code == 200 and len(mail_on.outbox) == 1
    assert client.get(f"/api/v1/applications/{app_id}", headers=auth).json()["state"] == "submitted"


def test_user_can_confirm_an_unclear_email_was_sent(client, auth, serve, mail_on):
    import smtplib

    app_id = prepared_app(client, auth, serve)
    connect_smtp(client, auth)
    choose_recipient(client, auth, app_id)
    mail_on.fail_send = smtplib.SMTPServerDisconnected("dropped")
    confirm(client, auth, app_id)
    out = client.post(f"/api/v1/applications/{app_id}/email-outcome", headers=auth, json={"sent": True}).json()
    assert out["state"] == "submitted" and out["outcome_status"] == "user_reported"
    assert client.post(f"/api/v1/applications/{app_id}/email-outcome", headers=auth,
                       json={"sent": True}).json()["error"]["code"] == "no_unclear_email"


# ---------------------------------------------------------------- limits and ownership -------------------
def test_daily_cap(client, auth, serve, mail_on, monkeypatch):
    monkeypatch.setattr(get_settings(), "mail_send_daily_cap", 1)
    first = prepared_app(client, auth, serve)
    connect_smtp(client, auth)
    choose_recipient(client, auth, first)
    confirm(client, auth, first)
    serve({"https://careers.acmepay.example/jobs/10": html(jsonld_page(dict(
        POSTING, title="Data Platform Lead", description="<p>Lead our data platform team building Kafka and Spark "
        "pipelines for analytics across the company, mentoring engineers and owning reliability.</p>" * 3 + CONTACT)))})
    second = client.post("/api/v1/jobs/import-link", headers=auth,
                         json={"url": "https://careers.acmepay.example/jobs/10"}).json()["application_id"]
    complete_package(client, auth, second)
    choose_recipient(client, auth, second)
    r = client.post(f"/api/v1/applications/{second}/request-confirmation", headers=auth)
    assert r.status_code == 422 and r.json()["error"]["code"] == "daily_email_limit"
    assert len(mail_on.outbox) == 1


def test_sent_messages_are_owner_only_and_deletable(client, auth, serve, mail_on, db):
    from tests.conftest import register_and_login

    app_id = prepared_app(client, auth, serve)
    connect_smtp(client, auth)
    choose_recipient(client, auth, app_id)
    confirm(client, auth, app_id)
    sid = client.get("/api/v1/sent-emails", headers=auth).json()[0]["id"]
    other = register_and_login(client, "member@example.com")
    assert client.get("/api/v1/sent-emails", headers=other).json() == []
    assert client.get(f"/api/v1/sent-emails/{sid}", headers=other).status_code == 404
    assert client.post(f"/api/v1/sent-emails/{sid}/attachment-link", headers=other).status_code == 404
    assert client.get("/api/v1/sent-email-attachments/download?token=forged").status_code == 404
    assert client.delete(f"/api/v1/sent-emails/{sid}", headers=auth).status_code == 200
    assert client.get("/api/v1/sent-emails", headers=auth).json() == []
    assert db.get(Application, uuid.UUID(app_id)).state == "submitted"  # deleting the copy changes nothing else
