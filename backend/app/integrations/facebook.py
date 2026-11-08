"""Facebook adapter — Meta Graph API for authorised **Pages** (§12.2).

Personal-profile publishing is not assumed to be supported; personal profiles use the
manual-copy workflow. Scopes: ``pages_show_list pages_manage_posts pages_read_engagement``.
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


class FacebookPagesAdapter(SocialAdapter):
    platform = "facebook"
    required_scopes = ("pages_show_list", "pages_manage_posts", "pages_read_engagement")
    capabilities = Capabilities(publish_text=True, media=True, metrics=True, reconcile=True, account_selection=True)

    @property
    def graph(self) -> str:
        return f"https://graph.facebook.com/{get_settings().meta_graph_version}"

    def authorize(self, state: str, code_challenge: str) -> str:
        s = get_settings()
        params = {"client_id": s.meta_app_id or "sandbox-app", "redirect_uri": self.redirect_uri(), "state": state,
                  "scope": ",".join(self.required_scopes), "response_type": "code"}
        return f"https://www.facebook.com/{s.meta_graph_version}/dialog/oauth?{urlencode(params)}"

    def exchange_code(self, code: str, code_verifier: str) -> TokenBundle:
        s = get_settings()
        with self.client() as c:
            r = c.get(f"{self.graph}/oauth/access_token", params={
                "client_id": s.meta_app_id or "sandbox-app", "redirect_uri": self.redirect_uri(),
                "client_secret": s.meta_app_secret.get_secret_value() if s.meta_app_secret else "", "code": code})
        if r.status_code != 200:
            raise classify_response(r, sent=False)
        d = r.json()
        with self.client(d["access_token"]) as c:
            perms = c.get(f"{self.graph}/me/permissions")
        granted = [p["permission"] for p in perms.json().get("data", []) if p.get("status") == "granted"] \
            if perms.status_code == 200 else []
        return TokenBundle(access_token=d["access_token"], expires_in=d.get("expires_in"), scopes=granted)

    def verify_connection(self, token: TokenBundle) -> list[AccountIdentity]:
        with self.client(token.access_token) as c:
            r = c.get(f"{self.graph}/me/accounts", params={"fields": "id,name,access_token,tasks"})
        if r.status_code != 200:
            raise classify_response(r, sent=False)
        pages = []
        for p in r.json().get("data", []):
            tasks = set(p.get("tasks", []))
            if tasks and not tasks & {"CREATE_CONTENT", "MANAGE"}:
                continue  # user can't post on this Page
            pages.append(AccountIdentity(external_id=p["id"], display_name=p.get("name", "Facebook Page"),
                                         account_type="page", granted_scopes=token.scopes,
                                         access_token=p.get("access_token")))
        return pages

    def publish(self, access_token: str, account_external_id: str, text: str, thread_parts: list[str],
                idempotency_key: str, image: dict[str, Any] | None = None) -> PublishResult:
        try:
            with self.client(access_token) as c:
                if image:  # photo post: Graph fetches the image from its URL; the text becomes the caption
                    r = c.post(f"{self.graph}/{account_external_id}/photos",
                               data={"url": image["image_url"], "message": text, "published": "true"})
                else:
                    r = c.post(f"{self.graph}/{account_external_id}/feed", data={"message": text})
        except httpx.TimeoutException as exc:
            raise PublishError("uncertain", "timeout", "Timed out after sending — outcome unknown",
                               request_sent=True) from exc
        except httpx.TransportError as exc:
            raise PublishError("transient", "network", "Network error", request_sent=False) from exc
        if r.status_code != 200:
            raise classify_response(r)
        d = r.json()
        post_id = d.get("post_id") or d["id"]  # photo posts return the photo id plus the feed post id
        return PublishResult(external_id=post_id, url=f"https://www.facebook.com/{post_id}")

    def get_publication_status(self, access_token: str, external_id: str) -> str:
        with self.client(access_token) as c:
            r = c.get(f"{self.graph}/{external_id}", params={"fields": "id"})
        if r.status_code == 200:
            return "published"
        if r.status_code in (400, 404):
            return "not_found"
        raise classify_response(r, sent=False)

    def find_publication(self, access_token: str, account_external_id: str, text: str,
                         since: datetime) -> PublishResult | None:
        with self.client(access_token) as c:
            r = c.get(f"{self.graph}/{account_external_id}/posts",
                      params={"fields": "id,message,created_time", "since": int(since.timestamp()) - 60, "limit": 25})
        if r.status_code != 200:
            raise classify_response(r, sent=False)
        for post in r.json().get("data", []):
            if (post.get("message") or "").strip() == text.strip():
                return PublishResult(external_id=post["id"], url=f"https://www.facebook.com/{post['id']}")
        return None

    def fetch_available_metrics(self, access_token: str, external_id: str) -> dict[str, float]:
        with self.client(access_token) as c:
            r = c.get(f"{self.graph}/{external_id}", params={"fields": "shares,reactions.summary(true),"
                                                                       "comments.summary(true)"})
        if r.status_code != 200:
            raise classify_response(r, sent=False)
        d = r.json()
        return {"reactions": float(((d.get("reactions") or {}).get("summary") or {}).get("total_count", 0)),
                "comments": float(((d.get("comments") or {}).get("summary") or {}).get("total_count", 0)),
                "shares": float((d.get("shares") or {}).get("count", 0))}

    def revoke_connection(self, token: TokenBundle) -> None:
        with self.client(token.access_token) as c:
            c.delete(f"{self.graph}/me/permissions")
