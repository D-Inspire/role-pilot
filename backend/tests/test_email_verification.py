"""Email verification on sign-up/sign-in, and the SMTP delivery every outgoing email depends on."""

from __future__ import annotations

import smtplib
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import SecretStr
from sqlalchemy import select

from app.core.config import get_settings
from app.models.user import User
from tests.conftest import PASSWORD

EMAIL = "new@example.com"


@pytest.fixture
def verification_on(monkeypatch):
    monkeypatch.setattr(get_settings(), "require_email_verification", True)


class FakeSMTP:
    """Stands in for ``smtplib.SMTP`` and records what would have been sent."""

    sent: list = []
    calls: list = []
    fail: Exception | None = None

    def __init__(self, host, port, timeout=None):
        FakeSMTP.calls.append(("connect", host, port))

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def starttls(self):
        FakeSMTP.calls.append(("starttls",))

    def login(self, user, password):
        FakeSMTP.calls.append(("login", user, password))

    def send_message(self, msg):
        if FakeSMTP.fail:
            raise FakeSMTP.fail
        FakeSMTP.sent.append(msg)


@pytest.fixture
def smtp(monkeypatch):
    FakeSMTP.sent, FakeSMTP.calls, FakeSMTP.fail = [], [], None
    s = get_settings()
    monkeypatch.setattr(s, "smtp_host", "smtp-relay.example.com")
    monkeypatch.setattr(s, "smtp_port", 587)
    monkeypatch.setattr(s, "smtp_username", "relay-user")
    monkeypatch.setattr(s, "smtp_password", SecretStr("relay-key"))
    monkeypatch.setattr(s, "smtp_from", "RolePilot <no-reply@example.com>")
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    return FakeSMTP


def _register(client, email=EMAIL):
    r = client.post("/api/v1/auth/register", json={"email": email, "password": PASSWORD, "display_name": "Nia New"})
    assert r.status_code == 201, r.text
    return r.json()


def _login(client, email=EMAIL):
    return client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD, "client": "mobile"})


def _verify(client, code, email=EMAIL):
    return client.post("/api/v1/auth/email/verify", json={"email": email, "code": code, "client": "mobile"})


def _wrong(code: str) -> str:
    return f"{(int(code) + 1) % 1_000_000:06d}"


def _age_code(db, seconds: int, email=EMAIL) -> None:
    user = db.scalar(select(User).where(User.email == email))
    user.email_code_sent_at = datetime.now(UTC) - timedelta(seconds=seconds)
    db.commit()


def test_register_creates_unverified_account_and_issues_code(client, verification_on):
    body = _register(client)
    assert body["email_verified"] is False
    assert len(body["dev_verification_code"]) == 6 and body["dev_verification_code"].isdigit()


def test_login_before_verifying_sends_fresh_code_and_no_tokens(client, db, verification_on):
    first = _register(client)["dev_verification_code"]
    _age_code(db, 120)  # past the resend cooldown
    r = _login(client)
    assert r.status_code == 403
    err = r.json()["error"]
    assert err["code"] == "email_not_verified" and err["details"]["email"] == EMAIL
    assert "access_token" not in r.text and "refresh_token" not in r.text
    fresh = err["details"]["dev_verification_code"]
    assert fresh
    if fresh != first:  # the new code replaces the old one (1-in-a-million chance they coincide)
        assert _verify(client, first).json()["error"]["code"] == "invalid_code"
    ok = _verify(client, fresh)
    assert ok.status_code == 200 and ok.json()["access_token"]


def test_wrong_password_never_triggers_a_code(client, verification_on):
    _register(client)
    r = client.post("/api/v1/auth/login", json={"email": EMAIL, "password": "wrong-password-123", "client": "mobile"})
    assert r.status_code == 401


def test_verify_signs_in_and_marks_verified(client, verification_on):
    code = _register(client)["dev_verification_code"]
    r = _verify(client, code)
    assert r.status_code == 200, r.text
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {r.json()['access_token']}"})
    assert me.json()["email_verified"] is True
    assert _login(client).status_code == 200
    again = _verify(client, code)
    assert again.status_code == 422 and again.json()["error"]["code"] == "already_verified"


def test_wrong_codes_lock_after_max_attempts(client, verification_on):
    code = _register(client)["dev_verification_code"]
    for _ in range(get_settings().email_code_max_attempts):
        r = _verify(client, _wrong(code))
        assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_code"
    locked = _verify(client, code)  # even the right code is refused once locked
    assert locked.status_code == 422 and locked.json()["error"]["code"] == "code_locked"


def test_expired_code_is_rejected(client, db, verification_on):
    code = _register(client)["dev_verification_code"]
    user = db.scalar(select(User).where(User.email == EMAIL))
    user.email_code_expires_at = datetime.now(UTC) - timedelta(seconds=1)
    db.commit()
    r = _verify(client, code)
    assert r.status_code == 422 and r.json()["error"]["code"] == "code_expired"


def test_unknown_email_and_malformed_code(client, verification_on):
    assert _verify(client, "123456", email="ghost@example.com").json()["error"]["code"] == "invalid_code"
    assert _verify(client, "12ab56").status_code == 422


def test_resend_respects_cooldown_and_replaces_code(client, db, verification_on):
    old = _register(client)["dev_verification_code"]
    wait = client.post("/api/v1/auth/email/resend", json={"email": EMAIL}).json()
    assert wait["retry_after_seconds"] > 0 and wait["dev_verification_code"] is None
    _age_code(db, 120)
    new = client.post("/api/v1/auth/email/resend", json={"email": EMAIL}).json()["dev_verification_code"]
    assert new
    if new != old:
        assert _verify(client, old).json()["error"]["code"] == "invalid_code"
    assert _verify(client, new).status_code == 200


def test_resend_reply_does_not_reveal_accounts(client, verification_on):
    r = client.post("/api/v1/auth/email/resend", json={"email": "ghost@example.com"}).json()
    assert r["dev_verification_code"] is None and r["retry_after_seconds"] == 0
    assert "on its way" in r["message"]


def test_codes_never_returned_outside_development(client, monkeypatch, verification_on):
    monkeypatch.setattr(get_settings(), "environment", "staging")
    assert _register(client)["dev_verification_code"] is None


def test_verification_off_keeps_direct_sign_in(client):
    body = _register(client)
    assert body["email_verified"] is True and body["dev_verification_code"] is None
    assert _login(client).status_code == 200


# ---------------------------------------------------------------- SMTP delivery ----------------
def test_verification_email_is_sent_over_starttls(client, smtp, verification_on):
    body = _register(client)
    assert body["dev_verification_code"] is None  # SMTP configured → the code only travels by email
    assert ("connect", "smtp-relay.example.com", 587) in smtp.calls
    assert ("starttls",) in smtp.calls and ("login", "relay-user", "relay-key") in smtp.calls
    msg = smtp.sent[-1]
    assert msg["To"] == EMAIL and msg["From"] == "RolePilot <no-reply@example.com>"
    code = msg["Subject"].split()[0]
    assert len(code) == 6 and code in msg.get_content()
    assert _verify(client, code).status_code == 200


def test_login_resend_email_carries_the_new_code(client, db, smtp, verification_on):
    _register(client)
    _age_code(db, 120)
    assert _login(client).json()["error"]["code"] == "email_not_verified"
    code = smtp.sent[-1]["Subject"].split()[0]
    assert len(smtp.sent) == 2 and _verify(client, code).status_code == 200


def test_forgot_password_email_contains_working_reset_link(client, smtp):
    _register(client)
    r = client.post("/api/v1/auth/password/forgot", json={"email": EMAIL})
    assert r.json()["dev_reset_token"] is None
    msg = smtp.sent[-1]
    assert msg["To"] == EMAIL and msg["Subject"] == "Reset your RolePilot password"
    link = next(line for line in msg.get_content().splitlines() if "/reset-password?token=" in line)
    assert link.startswith(get_settings().web_base_url)
    from urllib.parse import parse_qs, urlparse

    token = parse_qs(urlparse(link).query)["token"][0]
    ok = client.post("/api/v1/auth/password/reset", json={"token": token, "new_password": "a-brand-new-passphrase-42"})
    assert ok.status_code == 200, ok.text


def test_notification_email_is_sent_when_enabled(client, db, smtp):
    from app.notifications.service import notify

    _register(client)
    user = db.scalar(select(User).where(User.email == EMAIL))
    user.notification_preferences = {"email_enabled": True}
    db.commit()
    n = notify(db, user.id, "source_failure", "LinkedIn source failing", dedup_key="t1", severity="warning")
    assert n is not None and n.channel_status["email"] == "sent"
    assert smtp.sent[-1]["Subject"] == "RolePilot: LinkedIn source failing"
    assert "/notifications" in smtp.sent[-1].get_content()


def test_smtp_failure_is_reported_and_logged_without_secrets(smtp, caplog):
    from app.notifications.service import send_email

    smtp.fail = smtplib.SMTPAuthenticationError(535, b"bad credentials")
    with caplog.at_level("WARNING"):
        assert send_email(EMAIL, "hi", "body") == "failed"
    assert "email send failed" in caplog.text and "relay-key" not in caplog.text


def test_send_email_without_smtp_is_not_configured(monkeypatch):
    from app.notifications.service import send_email

    monkeypatch.setattr(get_settings(), "smtp_host", None)
    assert send_email(EMAIL, "hi", "body") == "not_configured"
