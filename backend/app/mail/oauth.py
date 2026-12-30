"""OAuth for Gmail and Microsoft mailboxes, always with the user's own app (MAIL-005/006).

Scopes are send-only plus what's needed to learn the address (Gmail: ``openid email``; Microsoft: ``User.Read``).
RolePilot never asks to read mail. Tokens are stored encrypted per mail account.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlencode

import httpx

from app.mail.app_credentials import MailAppCredentials
from app.mail.setup_guide import GMAIL_SCOPES, MICROSOFT_SCOPES, redirect_uri

# Test seam (like the job connectors' transports): tests route provider calls to an httpx.MockTransport.
transport: httpx.BaseTransport | None = None
TIMEOUT = 15.0


class MailAuthError(Exception):
    """kind: expired (sign in again) | consent (user/admin declined) | config (bad app settings) | network"""

    def __init__(self, kind: str, message: str) -> None:
        super().__init__(message)
        self.kind, self.message = kind, message


@dataclass
class TokenSet:
    access_token: str
    refresh_token: str | None
    expires_at: float
    scopes: list[str] = field(default_factory=list)

    def dumps(self) -> str:
        return json.dumps({"access_token": self.access_token, "refresh_token": self.refresh_token,
                           "expires_at": self.expires_at, "scopes": self.scopes})

    @classmethod
    def loads(cls, raw: str) -> TokenSet:
        d = json.loads(raw)
        return cls(d["access_token"], d.get("refresh_token"), float(d.get("expires_at") or 0), d.get("scopes") or [])

    @property
    def expired(self) -> bool:
        return self.expires_at - 60 < time.time()


@dataclass
class Identity:
    email: str
    name: str


def _client() -> httpx.Client:
    return httpx.Client(transport=transport, timeout=TIMEOUT, headers={"User-Agent": "RolePilot-Mail/1.0"})


def _auth_base(provider: str, creds: MailAppCredentials) -> str:
    if provider == "gmail":
        return "https://accounts.google.com/o/oauth2/v2/auth"
    return f"https://login.microsoftonline.com/{creds.tenant}/oauth2/v2.0/authorize"


def _token_url(provider: str, creds: MailAppCredentials) -> str:
    if provider == "gmail":
        return "https://oauth2.googleapis.com/token"
    return f"https://login.microsoftonline.com/{creds.tenant}/oauth2/v2.0/token"


def scopes_for(provider: str) -> list[str]:
    return GMAIL_SCOPES if provider == "gmail" else MICROSOFT_SCOPES


def authorize_url(provider: str, creds: MailAppCredentials, state: str, code_challenge: str) -> str:
    params = {"client_id": creds.client_id, "redirect_uri": redirect_uri(provider), "response_type": "code",
              "scope": " ".join(scopes_for(provider)), "state": state, "code_challenge": code_challenge,
              "code_challenge_method": "S256"}
    if provider == "gmail":
        # offline + consent: Google only returns a refresh token on a fresh consent.
        params |= {"access_type": "offline", "prompt": "consent", "include_granted_scopes": "true"}
    else:
        params |= {"response_mode": "query", "prompt": "select_account"}
    return f"{_auth_base(provider, creds)}?{urlencode(params)}"


def _token_request(provider: str, creds: MailAppCredentials, data: dict[str, str]) -> TokenSet:
    body = {"client_id": creds.client_id, "client_secret": creds.client_secret, **data}
    try:
        with _client() as c:
            r = c.post(_token_url(provider, creds), data=body, headers={"Accept": "application/json"})
    except httpx.HTTPError as exc:
        raise MailAuthError("network", f"Couldn't reach {provider}: {type(exc).__name__}") from exc
    payload: dict[str, Any] = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    if r.status_code != 200 or "access_token" not in payload:
        err = str(payload.get("error") or f"http_{r.status_code}")
        if err == "invalid_grant":
            raise MailAuthError("expired", "The mailbox sign-in expired or was revoked. Connect it again.")
        if err in ("invalid_client", "unauthorized_client"):
            raise MailAuthError("config", "Your OAuth app's Client ID or secret was rejected. Check them, or "
                                "create a new client secret if it expired.")
        if err in ("consent_required", "access_denied", "interaction_required"):
            raise MailAuthError("consent", "Permission wasn't granted. Connect again and allow sending email.")
        raise MailAuthError("config", f"The provider refused the sign-in ({err}).")
    granted = str(payload.get("scope") or "").split()
    return TokenSet(access_token=str(payload["access_token"]),
                    refresh_token=str(payload["refresh_token"]) if payload.get("refresh_token") else None,
                    expires_at=time.time() + float(payload.get("expires_in") or 3600), scopes=granted)


def exchange_code(provider: str, creds: MailAppCredentials, code: str, verifier: str) -> TokenSet:
    return _token_request(provider, creds, {"grant_type": "authorization_code", "code": code,
                                            "redirect_uri": redirect_uri(provider), "code_verifier": verifier})


def refresh(provider: str, creds: MailAppCredentials, tokens: TokenSet) -> TokenSet:
    if not tokens.refresh_token:
        raise MailAuthError("expired", "This mailbox needs to be connected again.")
    data = {"grant_type": "refresh_token", "refresh_token": tokens.refresh_token}
    if provider == "microsoft":
        data["scope"] = " ".join(MICROSOFT_SCOPES)
    new = _token_request(provider, creds, data)
    new.refresh_token = new.refresh_token or tokens.refresh_token  # Google keeps the original refresh token
    new.scopes = new.scopes or tokens.scopes
    return new


def identity(provider: str, tokens: TokenSet) -> Identity:
    url = ("https://openidconnect.googleapis.com/v1/userinfo" if provider == "gmail"
           else "https://graph.microsoft.com/v1.0/me?$select=mail,userPrincipalName,displayName")
    try:
        with _client() as c:
            r = c.get(url, headers={"Authorization": f"Bearer {tokens.access_token}"})
    except httpx.HTTPError as exc:
        raise MailAuthError("network", f"Couldn't reach {provider}: {type(exc).__name__}") from exc
    if r.status_code == 401:
        raise MailAuthError("expired", "The mailbox sign-in expired or was revoked. Connect it again.")
    if r.status_code != 200:
        raise MailAuthError("config", f"Couldn't read your mailbox address (HTTP {r.status_code}).")
    d = r.json()
    if provider == "gmail":
        if not d.get("email") or d.get("email_verified") is False:
            raise MailAuthError("config", "Google didn't return a verified email address for this account.")
        return Identity(str(d["email"]), str(d.get("name") or ""))
    email = d.get("mail") or d.get("userPrincipalName")
    if not email or "@" not in str(email):
        raise MailAuthError("config", "Microsoft didn't return an email address for this account.")
    return Identity(str(email), str(d.get("displayName") or ""))


def can_send(provider: str, tokens: TokenSet) -> bool:
    """Whether the granted scopes include sending (a user can untick it on Google's consent screen)."""
    need = "https://www.googleapis.com/auth/gmail.send" if provider == "gmail" else "mail.send"
    granted = [s.lower() for s in tokens.scopes]
    return not granted or need.lower() in granted or any(s.endswith("/mail.send") for s in granted)


def revoke(provider: str, tokens: TokenSet) -> bool:
    """Best effort. Google supports token revocation; Microsoft has no per-token revoke (the user removes the app's
    consent at https://account.microsoft.com/privacy/app-access or myapps.microsoft.com)."""
    if provider != "gmail":
        return False
    try:
        with _client() as c:
            r = c.post("https://oauth2.googleapis.com/revoke", data={"token": tokens.refresh_token or tokens.access_token})
        return r.status_code == 200
    except httpx.HTTPError:
        return False
