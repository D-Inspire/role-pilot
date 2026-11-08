"""LinkedIn adapter — official API only (§12.1).

* Auth: OAuth 2.0 authorization code; scopes ``openid profile w_member_social``.
* Identity: ``GET /v2/userinfo`` (OpenID Connect) → ``sub`` → ``urn:li:person:{sub}``.
* Publish: ``POST /rest/posts`` (versioned API; ``LinkedIn-Version`` header). The post URN is
  returned in the ``x-restli-id`` header. Photos go through the Images API first
  (``POST /rest/images?action=initializeUpload`` → ``PUT`` bytes → ``content.media.id``).
* Metrics: member post analytics require additional restricted permissions → not supported.

Verify current product access, versions and terms before enabling (docs/SOURCE_VALIDATION.md).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from urllib.parse import quote, urlencode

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

AUTH_URL = "https://www.linkedin.com/oauth/v2/authorization"
TOKEN_URL = "https://www.linkedin.com/oauth/v2/accessToken"  # noqa: S105 - endpoint URL, not a secret
REVOKE_URL = "https://www.linkedin.com/oauth/v2/revoke"
API = "https://api.linkedin.com"


class LinkedInAdapter(SocialAdapter):
    platform = "linkedin"
    required_scopes = ("openid", "profile", "w_member_social")
    capabilities = Capabilities(publish_text=True, threads=False, media=True, metrics=False, reconcile=True)

    def _headers(self) -> dict[str, str]:
        return {"LinkedIn-Version": get_settings().linkedin_api_version, "X-Restli-Protocol-Version": "2.0.0"}

    def authorize(self, state: str, code_challenge: str) -> str:
        s = get_settings()
        params = {"response_type": "code", "client_id": s.linkedin_client_id or "sandbox-client",
                  "redirect_uri": self.redirect_uri(), "state": state, "scope": " ".join(self.required_scopes)}
        return f"{AUTH_URL}?{urlencode(params)}"

    def exchange_code(self, code: str, code_verifier: str) -> TokenBundle:
        s = get_settings()
        with self.client() as c:
            r = c.post(TOKEN_URL, data={
                "grant_type": "authorization_code", "code": code, "redirect_uri": self.redirect_uri(),
                "client_id": s.linkedin_client_id or "sandbox-client",
                "client_secret": s.linkedin_client_secret.get_secret_value() if s.linkedin_client_secret else "",
            })
        if r.status_code != 200:
            raise classify_response(r, sent=False)
        d = r.json()
        return TokenBundle(access_token=d["access_token"], refresh_token=d.get("refresh_token"),
                           expires_in=d.get("expires_in"), scopes=str(d.get("scope", "")).replace(",", " ").split())

    def verify_connection(self, token: TokenBundle) -> list[AccountIdentity]:
        with self.client(token.access_token) as c:
            r = c.get(f"{API}/v2/userinfo")
        if r.status_code != 200:
            raise classify_response(r, sent=False)
        d = r.json()
        return [AccountIdentity(external_id=f"urn:li:person:{d['sub']}", display_name=d.get("name", "LinkedIn member"),
                                account_type="member", granted_scopes=token.scopes)]

    def _upload_image(self, access_token: str, owner: str, image: dict[str, Any]) -> str:
        """Images API: initializeUpload → PUT bytes → image URN. Nothing is posted yet, so failures are safe."""
        data, ctype = self.fetch_image(image["image_url"])
        try:
            with self.client(access_token, headers=self._headers()) as c:
                r = c.post(f"{API}/rest/images", params={"action": "initializeUpload"},
                           json={"initializeUploadRequest": {"owner": owner}})
                if r.status_code != 200:
                    raise classify_response(r, sent=False)
                value = r.json()["value"]
                up = c.put(value["uploadUrl"], content=data, headers={"Content-Type": ctype})
                if up.status_code not in (200, 201):
                    raise classify_response(up, sent=False)
        except httpx.HTTPError as exc:
            raise PublishError("transient", "image_upload_failed", "Photo upload failed before posting",
                               request_sent=False) from exc
        return str(value["image"])

    def publish(self, access_token: str, account_external_id: str, text: str, thread_parts: list[str],
                idempotency_key: str, image: dict[str, Any] | None = None) -> PublishResult:
        body: dict[str, Any] = {"author": account_external_id, "commentary": text, "visibility": "PUBLIC",
                                "distribution": {"feedDistribution": "MAIN_FEED", "targetEntities": [],
                                                 "thirdPartyDistributionChannels": []},
                                "lifecycleState": "PUBLISHED", "isReshareDisabledByAuthor": False}
        if image:
            urn = self._upload_image(access_token, account_external_id, image)
            body["content"] = {"media": {"id": urn, "altText": str(image.get("alt", ""))[:4000]}}
        try:
            with self.client(access_token, headers=self._headers()) as c:
                r = c.post(f"{API}/rest/posts", json=body)
        except httpx.TimeoutException as exc:
            raise PublishError("uncertain", "timeout", "Timed out after sending — outcome unknown",
                               request_sent=True) from exc
        except httpx.TransportError as exc:
            raise PublishError("transient", "network", "Network error before the request completed",
                               request_sent=False) from exc
        if r.status_code not in (200, 201):
            raise classify_response(r)
        urn = r.headers.get("x-restli-id") or r.json().get("id", "")
        return PublishResult(external_id=urn, url=f"https://www.linkedin.com/feed/update/{urn}/",
                             raw={"status": r.status_code})

    def get_publication_status(self, access_token: str, external_id: str) -> str:
        with self.client(access_token, headers=self._headers()) as c:
            r = c.get(f"{API}/rest/posts/{quote(external_id, safe='')}")
        if r.status_code == 200:
            return "published"
        if r.status_code == 404:
            return "not_found"
        raise classify_response(r, sent=False)

    def find_publication(self, access_token: str, account_external_id: str, text: str,
                         since: datetime) -> PublishResult | None:
        with self.client(access_token, headers={**self._headers(), "X-RestLi-Method": "FINDER"}) as c:
            r = c.get(f"{API}/rest/posts", params={"author": account_external_id, "q": "author", "count": 20})
        if r.status_code != 200:
            raise classify_response(r, sent=False)
        for el in r.json().get("elements", []):
            created = el.get("createdAt", 0) / 1000
            if el.get("commentary", "").strip() == text.strip() and created >= since.timestamp() - 60:
                urn = el["id"]
                return PublishResult(external_id=urn, url=f"https://www.linkedin.com/feed/update/{urn}/")
        return None

    def revoke_connection(self, token: TokenBundle) -> None:
        s = get_settings()
        with self.client() as c:
            c.post(REVOKE_URL, data={"token": token.access_token, "client_id": s.linkedin_client_id or "sandbox-client",
                                     "client_secret": s.linkedin_client_secret.get_secret_value()
                                     if s.linkedin_client_secret else ""})
