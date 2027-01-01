"""Each user's own connected mailboxes (PRD v1.2 Phase 3, MAIL-005…006a). Nothing is sent in this phase."""

from __future__ import annotations

import smtplib
import time
import uuid
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from sqlalchemy import select

from app.mail import oauth, smtp
from app.models.mail import MailAccount
from app.models.publishing import OAuthState, SecretRecord

ACCESS, REFRESH = "ya29.access-token-SECRET", "1//refresh-token-SECRET"
CLIENT_SECRET = "GOCSPX-client-secret-SECRET"


class Provider:
    """A fake Google / Microsoft: token endpoint, identity endpoint and revoke, recording every request."""

    def __init__(self) -> None:
        self.calls: list[httpx.Request] = []
        self.token_reply: tuple[int, dict] = (200, {"access_token": ACCESS, "refresh_token": REFRESH, "expires_in": 3600,
                                                    "scope": "openid email https://www.googleapis.com/auth/gmail.send"})
        self.email = "ada.tester@gmail.com"

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request)
        url = str(request.url)
        if url.endswith("/token"):
            return httpx.Response(self.token_reply[0], json=self.token_reply[1])
        if "openidconnect.googleapis.com" in url:
            if request.headers["authorization"] != f"Bearer {self.token_reply[1].get('access_token')}":
                return httpx.Response(401)
            return httpx.Response(200, json={"email": self.email, "email_verified": True, "name": "Ada Tester"})
        if "graph.microsoft.com" in url:
            return httpx.Response(200, json={"mail": self.email, "displayName": "Ada Tester"})
        if url.endswith("/revoke"):
            return httpx.Response(200)
        return httpx.Response(404)


@pytest.fixture
def provider(monkeypatch: pytest.MonkeyPatch) -> Provider:
    fake = Provider()
    monkeypatch.setattr(oauth, "transport", httpx.MockTransport(fake))
    return fake


class FakeSMTP:
    instances: list[FakeSMTP] = []
    password = "good-app-password"
    offers_tls = True
    hangs_up = False  # Gmail/Yahoo close the connection instead of replying 535

    def __init__(self, host: str, port: int, timeout: float = 0, context: object = None) -> None:
        self.host, self.port, self.logged_in, self.tls, self.sent = host, port, None, context is not None, []
        FakeSMTP.instances.append(self)

    def ehlo(self) -> None: ...

    def has_extn(self, name: str) -> bool:
        return FakeSMTP.offers_tls

    def starttls(self, context: object = None) -> None:
        self.tls = True

    def login(self, user: str, password: str) -> None:
        if password != FakeSMTP.password and FakeSMTP.hangs_up:
            raise smtplib.SMTPServerDisconnected("Connection unexpectedly closed")
        if password != FakeSMTP.password:
            raise smtplib.SMTPAuthenticationError(535, b"5.7.8 Username and Password not accepted")
        self.logged_in = user

    def send_message(self, *a: object, **k: object) -> None:  # pragma: no cover - must never be called here
        self.sent.append(a)

    def quit(self) -> None: ...


@pytest.fixture
def fake_smtp(monkeypatch: pytest.MonkeyPatch) -> type[FakeSMTP]:
    FakeSMTP.instances, FakeSMTP.offers_tls, FakeSMTP.hangs_up = [], True, False
    monkeypatch.setattr(smtp, "smtp_factory", FakeSMTP)
    monkeypatch.setattr(smtp, "smtp_ssl_factory", FakeSMTP)
    monkeypatch.setattr(smtp, "resolve_hosts", False)
    return FakeSMTP


def save_app(client, auth, provider="gmail", tenant=None):
    r = client.put(f"/api/v1/mail-accounts/apps/{provider}", headers=auth,
                   json={"client_id": "1234567890-abc.apps.googleusercontent.com", "client_secret": CLIENT_SECRET,
                         "tenant": tenant})
    assert r.status_code == 200, r.text


def connect(client, auth, provider_key="gmail", client_kind="web"):
    start = client.post(f"/api/v1/mail-accounts/oauth/{provider_key}/start?client={client_kind}", headers=auth)
    assert start.status_code == 200, start.text
    q = parse_qs(urlparse(start.json()["authorization_url"]).query)
    cb = client.get(f"/api/v1/mail-accounts/oauth/{provider_key}/callback",
                    params={"code": "auth-code", "state": q["state"][0]}, follow_redirects=False)
    return q, cb


# ---------------------------------------------------------------- setup guide & own app -----------------
def test_setup_guide_has_console_links_and_redirect_uris(client, auth):
    g = client.get("/api/v1/mail-accounts/setup", headers=auth).json()
    assert g["recommended"] == "smtp"
    links = {s["url"] for p in ("gmail", "microsoft") for s in g[p]["steps"] if s["url"]}
    assert "https://console.cloud.google.com/auth/clients" in links
    assert "https://entra.microsoft.com/#view/Microsoft_AAD_RegisteredApps/ApplicationsListBlade" in links
    assert g["gmail"]["redirect_uri"].endswith("/api/v1/mail-accounts/oauth/gmail/callback")
    assert "https://www.googleapis.com/auth/gmail.send" in g["gmail"]["scopes"]
    assert "Mail.Send" in g["microsoft"]["scopes"]
    presets = {p["key"]: p for p in g["smtp"]["presets"]}
    assert presets["gmail"]["app_password_url"] == "https://myaccount.google.com/apppasswords"
    assert (presets["gmail"]["host"], presets["gmail"]["port"]) == ("smtp.gmail.com", 587)


def test_own_app_credentials_are_per_user_and_never_returned(client, auth):
    from tests.conftest import register_and_login

    save_app(client, auth)
    listing = client.get("/api/v1/mail-accounts", headers=auth)
    assert listing.json()["apps"]["gmail"] == {"configured": True, "client_id_hint": "1234….com", "tenant": None}
    assert CLIENT_SECRET not in listing.text
    other = register_and_login(client, "member@example.com")
    assert client.get("/api/v1/mail-accounts", headers=other).json()["apps"]["gmail"]["configured"] is False
    assert client.post("/api/v1/mail-accounts/oauth/gmail/start", headers=other).json()["error"]["code"] \
        == "app_credentials_required"
    assert client.delete("/api/v1/mail-accounts/apps/gmail", headers=auth).status_code == 200
    assert client.get("/api/v1/mail-accounts", headers=auth).json()["apps"]["gmail"]["configured"] is False


# ---------------------------------------------------------------- OAuth -------------------------------------
def test_gmail_connect_flow(client, auth, provider, db):
    save_app(client, auth)
    q, cb = connect(client, auth)
    assert q["client_id"] == ["1234567890-abc.apps.googleusercontent.com"] and q["code_challenge_method"] == ["S256"]
    assert "https://www.googleapis.com/auth/gmail.send" in q["scope"][0] and q["access_type"] == ["offline"]
    assert q["redirect_uri"][0].endswith("/mail-accounts/oauth/gmail/callback")
    assert cb.status_code in (302, 307)
    assert cb.headers["location"].startswith("http://localhost:3000/settings/mailboxes?connected=gmail")
    token_call = next(c for c in provider.calls if str(c.url).endswith("/token"))
    body = parse_qs(token_call.content.decode())
    assert body["code_verifier"][0] and body["client_secret"] == [CLIENT_SECRET]  # the user's own app

    out = client.get("/api/v1/mail-accounts", headers=auth)
    acct = out.json()["accounts"][0]
    assert (acct["provider"], acct["email_address"], acct["status"], acct["is_default"]) == \
        ("gmail", "ada.tester@gmail.com", "connected", True)
    assert ACCESS not in out.text and REFRESH not in out.text
    row = db.scalar(select(MailAccount))
    secret = db.get(SecretRecord, row.token_reference)
    assert ACCESS not in secret.ciphertext and REFRESH not in secret.ciphertext  # encrypted at rest


def test_oauth_state_is_single_use_and_mobile_returns_to_app(client, auth, provider, db):
    save_app(client, auth)
    q, cb = connect(client, auth, client_kind="mobile")
    assert cb.headers["location"].startswith("rolepilot://app/mailboxes?connected=gmail")
    again = client.get("/api/v1/mail-accounts/oauth/gmail/callback",
                       params={"code": "auth-code", "state": q["state"][0]}, follow_redirects=False)
    assert "error=invalid_oauth_state" in again.headers["location"]
    denied = client.get("/api/v1/mail-accounts/oauth/gmail/callback", params={"error": "access_denied", "state": "x"},
                        follow_redirects=False)
    assert "error=access_denied" in denied.headers["location"]
    # Expired state
    start = client.post("/api/v1/mail-accounts/oauth/gmail/start", headers=auth).json()
    state = parse_qs(urlparse(start["authorization_url"]).query)["state"][0]
    for rec in db.scalars(select(OAuthState)).all():
        rec.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db.commit()
    late = client.get("/api/v1/mail-accounts/oauth/gmail/callback", params={"code": "c", "state": state},
                      follow_redirects=False)
    assert "error=invalid_oauth_state" in late.headers["location"]


def test_send_permission_must_be_granted(client, auth, provider):
    save_app(client, auth)
    provider.token_reply = (200, {"access_token": ACCESS, "refresh_token": REFRESH, "expires_in": 3600,
                                  "scope": "openid email"})  # user unticked "send email" on Google's screen
    _, cb = connect(client, auth)
    assert "error=mail_consent" in cb.headers["location"]
    assert client.get("/api/v1/mail-accounts", headers=auth).json()["accounts"] == []


def test_microsoft_connect_uses_tenant_and_graph(client, auth, provider):
    save_app(client, auth, "microsoft", tenant="consumers")
    provider.email = "ada@outlook.com"
    provider.token_reply = (200, {"access_token": ACCESS, "refresh_token": REFRESH, "expires_in": 3600,
                                  "scope": "User.Read Mail.Send"})
    start = client.post("/api/v1/mail-accounts/oauth/microsoft/start", headers=auth).json()
    assert start["authorization_url"].startswith("https://login.microsoftonline.com/consumers/oauth2/v2.0/authorize")
    _, cb = connect(client, auth, "microsoft")
    assert "connected=microsoft" in cb.headers["location"]
    acct = client.get("/api/v1/mail-accounts", headers=auth).json()["accounts"][0]
    assert (acct["provider"], acct["email_address"]) == ("microsoft", "ada@outlook.com")


def test_test_refreshes_expired_tokens_and_marks_revoked_ones(client, auth, provider, db):
    save_app(client, auth)
    connect(client, auth)
    row = db.scalar(select(MailAccount))
    # Make the stored token look expired → Test refreshes it.
    from app.core.security import token_encryptor

    secret = db.get(SecretRecord, row.token_reference)
    stale = oauth.TokenSet("old-access", REFRESH, time.time() - 10, ["https://www.googleapis.com/auth/gmail.send"])
    secret.ciphertext = token_encryptor().encrypt_str(stale.dumps())
    db.commit()
    r = client.post(f"/api/v1/mail-accounts/{row.id}/test", headers=auth).json()
    assert r["status"] == "connected" and r["last_error"] is None
    refresh_call = [c for c in provider.calls if str(c.url).endswith("/token")][-1]
    assert parse_qs(refresh_call.content.decode())["grant_type"] == ["refresh_token"]
    # Revoked at Google → invalid_grant → the account needs reconnecting.
    db.refresh(secret)
    secret.ciphertext = token_encryptor().encrypt_str(stale.dumps())
    db.commit()
    provider.token_reply = (400, {"error": "invalid_grant"})
    r = client.post(f"/api/v1/mail-accounts/{row.id}/test", headers=auth).json()
    assert r["status"] == "expired" and "Connect it again" in r["last_error"]


# ---------------------------------------------------------------- SMTP --------------------------------------
SMTP_BODY = {"email_address": "ada.tester@gmail.com", "host": "smtp.gmail.com", "port": 587, "security": "starttls",
             "password": "good-app-password"}


def test_smtp_connect_signs_in_without_sending(client, auth, fake_smtp, db):
    r = client.post("/api/v1/mail-accounts/smtp", headers=auth, json=SMTP_BODY)
    assert r.status_code == 201, r.text
    assert r.json()["provider"] == "smtp" and r.json()["is_default"] is True and "password" not in r.text
    conn = fake_smtp.instances[-1]
    assert conn.tls and conn.logged_in == "ada.tester@gmail.com" and conn.sent == []
    secret = db.get(SecretRecord, db.scalar(select(MailAccount)).token_reference)
    assert "good-app-password" not in secret.ciphertext
    # Re-adding the same mailbox updates it instead of duplicating.
    client.post("/api/v1/mail-accounts/smtp", headers=auth, json=SMTP_BODY)
    assert len(client.get("/api/v1/mail-accounts", headers=auth).json()["accounts"]) == 1
    assert client.post(f"/api/v1/mail-accounts/{r.json()['id']}/test", headers=auth).json()["status"] == "connected"


def test_smtp_rejections(client, auth, fake_smtp):
    bad_pw = client.post("/api/v1/mail-accounts/smtp", headers=auth, json={**SMTP_BODY, "password": "my-normal-pw"})
    assert bad_pw.status_code == 422 and bad_pw.json()["error"]["code"] == "smtp_auth"
    fake_smtp.offers_tls = False
    no_tls = client.post("/api/v1/mail-accounts/smtp", headers=auth, json=SMTP_BODY)
    assert no_tls.json()["error"]["code"] == "smtp_tls"
    fake_smtp.offers_tls = True
    for override, code in (({"port": 25}, "invalid_smtp_port"), ({"host": "localhost"}, "invalid_smtp_host"),
                           ({"host": "mail.corp.internal"}, "invalid_smtp_host"),
                           ({"host": "smtp.gmail.com:25"}, "invalid_smtp_host"),
                           ({"port": 465, "security": "starttls"}, "invalid_smtp_security"),
                           ({"email_address": "not-an-email"}, "invalid_recipient")):
        r = client.post("/api/v1/mail-accounts/smtp", headers=auth, json={**SMTP_BODY, **override})
        assert r.status_code == 422 and r.json()["error"]["code"] == code, (override, r.text)
    assert client.get("/api/v1/mail-accounts", headers=auth).json()["accounts"] == []


def test_gmail_hanging_up_at_sign_in_is_a_login_problem_not_a_network_one(client, auth, fake_smtp):
    fake_smtp.hangs_up = True
    r = client.post("/api/v1/mail-accounts/smtp", headers=auth, json={**SMTP_BODY, "password": "my-normal-pw"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "smtp_auth"
    assert "app password" in r.json()["error"]["message"]


def test_gmail_app_password_spaces_are_removed(client, auth, fake_smtp, monkeypatch):
    monkeypatch.setattr(fake_smtp, "password", "abcdefghijklmnop")
    r = client.post("/api/v1/mail-accounts/smtp", headers=auth, json={**SMTP_BODY, "password": " abcd efgh ijkl mnop "})
    assert r.status_code == 201, r.text
    # Other servers get the password exactly as typed (minus surrounding spaces): spaces can be part of it.
    assert smtp.app_password("mail.example.org", " pass with spaces ") == "pass with spaces"


def test_smtp_host_must_resolve_to_public_addresses(monkeypatch):
    import socket

    from app.core.errors import ValidationFailed

    monkeypatch.setattr(smtp, "resolve_hosts", True)
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [(0, 0, 0, "", ("10.0.0.5", 587))])
    with pytest.raises(ValidationFailed):
        smtp.validate_server("smtp.evil.example", 587, "starttls")


# ---------------------------------------------------------------- lifecycle ---------------------------------
def test_default_disconnect_ownership_and_applicant_mismatch(client, auth, fake_smtp, provider, db):
    from tests.conftest import register_and_login

    client.put("/api/v1/profile/applicant", headers=auth, json={"values": {"email": "ada@personal.example"}})
    first = client.post("/api/v1/mail-accounts/smtp", headers=auth, json=SMTP_BODY).json()
    save_app(client, auth)
    connect(client, auth)
    data = client.get("/api/v1/mail-accounts", headers=auth).json()
    assert data["applicant_email"] == "ada@personal.example"
    gmail = next(a for a in data["accounts"] if a["provider"] == "gmail")
    assert gmail["is_default"] is False  # the first mailbox stays the default
    assert client.post(f"/api/v1/mail-accounts/{gmail['id']}/default", headers=auth).json()["is_default"] is True
    assert {a["provider"]: a["is_default"] for a in client.get("/api/v1/mail-accounts", headers=auth).json()["accounts"]} \
        == {"gmail": True, "smtp": False}

    other = register_and_login(client, "member@example.com")
    assert client.post(f"/api/v1/mail-accounts/{gmail['id']}/test", headers=other).status_code == 404
    assert client.delete(f"/api/v1/mail-accounts/{gmail['id']}?confirm=true", headers=other).status_code == 404

    assert client.delete(f"/api/v1/mail-accounts/{gmail['id']}", headers=auth).json()["error"]["code"] \
        == "confirm_required"
    out = client.delete(f"/api/v1/mail-accounts/{gmail['id']}?confirm=true", headers=auth).json()
    assert out["revoked_at_provider"] is True and any(str(c.url).endswith("/revoke") for c in provider.calls)
    remaining = client.get("/api/v1/mail-accounts", headers=auth).json()["accounts"]
    assert [(a["id"], a["is_default"]) for a in remaining] == [(first["id"], True)]  # default promoted
    assert db.scalar(select(SecretRecord).where(SecretRecord.purpose == "mail_token:gmail")) is None
    assert client.post(f"/api/v1/mail-accounts/{uuid.uuid4()}/test", headers=auth).status_code == 404
