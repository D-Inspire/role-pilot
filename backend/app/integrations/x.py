"""X adapter — X API v2 with OAuth 2.0 (PKCE) user context (§12.3).

Scopes: ``tweet.read tweet.write users.read offline.access`` (required) plus ``media.write``
(optional, for photos: ``POST /2/media/upload``). Threads are created by replying to the previous post. Write access, quotas and pricing tiers change — verify before enabling.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from urllib.parse import urlencode

import httpx

from app.core.config import get_settings
from app.integrations.base import (
    AccountIdentity,
    Capabilities,
    PublishError,
    PublishResult,
    SocialAdapter,
    TokenBundle,
    classify_response,
)

API = "https://api.x.com/2"
MEDIA_SCOPE = "media.write"  # requested, not required: without it posts go out only when they have no photo


class XAdapter(SocialAdapter):
    platform = "x"
    required_scopes = ("tweet.read", "tweet.write", "users.read", "offline.access")
    capabilities = Capabilities(publish_text=True, threads=True, media=True, metrics=True, reconcile=True)

    def authorize(self, state: str, code_challenge: str) -> str:
        s = get_settings()
        params = {"response_type": "code", "client_id": s.x_client_id or "sandbox-client",
                  "redirect_uri": self.redirect_uri(), "scope": " ".join((*self.required_scopes, MEDIA_SCOPE)),
                  "state": state,
                  "code_challenge": code_challenge, "code_challenge_method": "S256"}
        return f"https://x.com/i/oauth2/authorize?{urlencode(params)}"

    def _basic_auth(self) -> httpx.BasicAuth | None:
        """Confidential clients authenticate with HTTP Basic; public (PKCE-only) clients send client_id."""
        s = get_settings()
        if s.x_client_secret:
            return httpx.BasicAuth(s.x_client_id or "", s.x_client_secret.get_secret_value())
        return None

    def exchange_code(self, code: str, code_verifier: str) -> TokenBundle:
        s = get_settings()
        with self.client(auth=self._basic_auth()) as c:
            r = c.post(f"{API}/oauth2/token", data={
                "grant_type": "authorization_code", "code": code, "redirect_uri": self.redirect_uri(),
                "client_id": s.x_client_id or "sandbox-client", "code_verifier": code_verifier})
        if r.status_code != 200:
            raise classify_response(r, sent=False)
        d = r.json()
        return TokenBundle(access_token=d["access_token"], refresh_token=d.get("refresh_token"),
                           expires_in=d.get("expires_in"), scopes=str(d.get("scope", "")).split())

    def verify_connection(self, token: TokenBundle) -> list[AccountIdentity]:
        with self.client(token.access_token) as c:
            r = c.get(f"{API}/users/me")
        if r.status_code != 200:
            raise classify_response(r, sent=False)
        d = r.json()["data"]
        return [AccountIdentity(external_id=d["id"], display_name=f"@{d.get('username', d['id'])}",
                                account_type="user", granted_scopes=token.scopes)]

    def _post(self, c: httpx.Client, text: str, reply_to: str | None, media_id: str | None = None) -> httpx.Response:
        body: dict[str, object] = {"text": text}
        if reply_to:
            body["reply"] = {"in_reply_to_tweet_id": reply_to}
        if media_id:
            body["media"] = {"media_ids": [media_id]}
        return c.post(f"{API}/tweets", json=body)

    def _upload_image(self, access_token: str, image: dict[str, Any]) -> str:
        data, ctype = self.fetch_image(image["image_url"])
        try:
            with self.client(access_token) as c:
                r = c.post(f"{API}/media/upload", data={"media_category": "tweet_image"},
                           files={"media": ("photo", data, ctype)})
        except httpx.HTTPError as exc:
            raise PublishError("transient", "image_upload_failed", "Photo upload failed before posting",
                               request_sent=False) from exc
        if r.status_code not in (200, 201):
            raise classify_response(r, sent=False)
        return str(r.json()["data"]["id"])

    def publish(self, access_token: str, account_external_id: str, text: str, thread_parts: list[str],
                idempotency_key: str, image: dict[str, Any] | None = None) -> PublishResult:
        parts = thread_parts or [text]
        ids: list[str] = []
        media_id = self._upload_image(access_token, image) if image else None  # nothing posted yet if this fails
        with self.client(access_token) as c:
            for part in parts:
                try:
                    r = self._post(c, part, ids[-1] if ids else None, None if ids else media_id)
                except httpx.TimeoutException as exc:
                    raise PublishError("uncertain", "timeout", "Timed out after sending — outcome unknown",
                                       request_sent=True, diagnostics={"posted_parts": ids}) from exc
                except httpx.TransportError as exc:
                    if ids:
                        raise PublishError("uncertain", "partial_thread", "Thread partially published",
                                           request_sent=True, diagnostics={"posted_parts": ids}) from exc
                    raise PublishError("transient", "network", "Network error", request_sent=False) from exc
                if r.status_code not in (200, 201):
                    err = classify_response(r, sent=True)
                    if ids:  # never silently retry a half-published thread
                        err.category, err.diagnostics["posted_parts"] = "uncertain", ids
                    raise err
                ids.append(r.json()["data"]["id"])
        return PublishResult(external_id=ids[0], url=f"https://x.com/i/web/status/{ids[0]}",
                             raw={"thread_ids": ids})

    def get_publication_status(self, access_token: str, external_id: str) -> str:
        with self.client(access_token) as c:
            r = c.get(f"{API}/tweets/{external_id}")
        if r.status_code == 200 and "data" in r.json():
            return "published"
        if r.status_code in (200, 404):
            return "not_found"
        raise classify_response(r, sent=False)

    def find_publication(self, access_token: str, account_external_id: str, text: str,
                         since: datetime) -> PublishResult | None:
        with self.client(access_token) as c:
            r = c.get(f"{API}/users/{account_external_id}/tweets",
                      params={"max_results": 20, "start_time": since.strftime("%Y-%m-%dT%H:%M:%SZ"),
                              "tweet.fields": "created_at,text"})
        if r.status_code != 200:
            raise classify_response(r, sent=False)
        for t in r.json().get("data", []) or []:
            if t.get("text", "").strip() == text.strip():
                return PublishResult(external_id=t["id"], url=f"https://x.com/i/web/status/{t['id']}")
        return None

    def fetch_available_metrics(self, access_token: str, external_id: str) -> dict[str, float]:
        with self.client(access_token) as c:
            r = c.get(f"{API}/tweets/{external_id}", params={"tweet.fields": "public_metrics"})
        if r.status_code != 200:
            raise classify_response(r, sent=False)
        m = (r.json().get("data") or {}).get("public_metrics") or {}
        return {k: float(v) for k, v in m.items()}

    def revoke_connection(self, token: TokenBundle) -> None:
        s = get_settings()
        with self.client(auth=self._basic_auth()) as c:
            c.post(f"{API}/oauth2/revoke",
                   data={"token": token.access_token, "client_id": s.x_client_id or "sandbox-client",
                         "token_type_hint": "access_token"})
