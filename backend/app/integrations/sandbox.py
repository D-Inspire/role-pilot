"""In-process simulator of the LinkedIn / Meta Graph / X endpoints used by the adapters.

Used when ``INTEGRATIONS_MODE=sandbox`` (the default for development) and by tests, so that the
*real adapter code* is exercised without touching production accounts. Accounts created in
sandbox mode are flagged ``is_sandbox`` and labelled in the UI. Failure injection lets tests
simulate timeouts-after-send, rate limits, auth revocation and 5xx responses.
"""

from __future__ import annotations

import itertools
import json
import threading
import time
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import parse_qs, unquote

import httpx


@dataclass
class SandboxState:
    posts: dict[str, list[dict[str, Any]]] = field(default_factory=lambda: {"linkedin": [], "facebook": [], "x": []})
    fail_next: dict[str, list[str]] = field(default_factory=lambda: {"linkedin": [], "facebook": [], "x": []})
    revoked_tokens: set[str] = field(default_factory=set)
    uploads: set[str] = field(default_factory=set)
    counter: itertools.count = field(default_factory=lambda: itertools.count(1000))  # type: ignore[type-arg]
    lock: threading.Lock = field(default_factory=threading.Lock)

    def reset(self) -> None:
        self.posts = {"linkedin": [], "facebook": [], "x": []}
        self.fail_next = {"linkedin": [], "facebook": [], "x": []}
        self.revoked_tokens = set()
        self.uploads = set()

    def inject(self, platform: str, mode: str) -> None:
        self.fail_next[platform].append(mode)


SANDBOX = SandboxState()


def _json(status: int, data: Any, headers: dict[str, str] | None = None) -> httpx.Response:
    return httpx.Response(status, content=json.dumps(data).encode(), headers={"content-type": "application/json",
                                                                              **(headers or {})})


def _token(request: httpx.Request) -> str | None:
    auth = request.headers.get("authorization", "")
    return auth[7:] if auth.lower().startswith("bearer ") else None


def _form(request: httpx.Request) -> dict[str, str]:
    return {k: v[0] for k, v in parse_qs(request.content.decode()).items()}


def _failure(platform: str, request: httpx.Request) -> httpx.Response | str | None:
    if not SANDBOX.fail_next[platform]:
        return None
    mode = SANDBOX.fail_next[platform].pop(0)
    if mode == "timeout_before_send":
        raise httpx.ConnectError("sandbox: connection failed", request=request)
    if mode == "rate_limit":
        return _json(429, {"message": "rate limited"}, {"retry-after": "60"})
    if mode == "server_error":
        return _json(503, {"message": "unavailable"})
    if mode == "auth":
        return _json(401, {"message": "token revoked"})
    if mode == "forbidden":
        return _json(403, {"message": "missing permission"})
    return mode  # e.g. "timeout_after_send" handled by caller after creating the post


def _create(platform: str, author: str, text: str, media: str | None = None) -> dict[str, Any]:
    with SANDBOX.lock:
        n = next(SANDBOX.counter)
    pid = {"linkedin": f"urn:li:share:{n}", "facebook": f"{author}_{n}", "x": str(n)}[platform]
    post = {"id": pid, "author": author, "text": text, "created": time.time(), "media": media}
    SANDBOX.posts[platform].append(post)
    return post


def handler(request: httpx.Request) -> httpx.Response:
    host = request.url.host
    path = unquote(request.url.path)
    token = _token(request)
    if token and token in SANDBOX.revoked_tokens:
        return _json(401, {"message": "revoked"})

    # ---- LinkedIn --------------------------------------------------------------------
    if host == "www.linkedin.com":
        if path.endswith("/accessToken"):
            return _json(200, {"access_token": f"li-sandbox-{_form(request).get('code', 'x')}", "expires_in": 5184000,
                               "scope": "openid,profile,w_member_social"})
        if path.endswith("/revoke"):
            SANDBOX.revoked_tokens.add(_form(request).get("token", ""))
            return _json(200, {})
        if path.startswith("/dms-uploads/") and request.method == "PUT":
            SANDBOX.uploads.add(path.removeprefix("/dms-uploads/"))
            return httpx.Response(201)
    if host == "api.linkedin.com":
        if path == "/v2/userinfo":
            return _json(200, {"sub": "sandbox-member", "name": "Sandbox LinkedIn Member"})
        if path == "/rest/images" and request.method == "POST":
            with SANDBOX.lock:
                n = next(SANDBOX.counter)
            return _json(200, {"value": {"uploadUrl": f"https://www.linkedin.com/dms-uploads/img-{n}",
                                         "image": f"urn:li:image:img-{n}"}})
        if path == "/rest/posts" and request.method == "POST":
            fail = _failure("linkedin", request)
            if isinstance(fail, httpx.Response):
                return fail
            body = json.loads(request.content)
            media = ((body.get("content") or {}).get("media") or {}).get("id")
            if media and media.removeprefix("urn:li:image:") not in SANDBOX.uploads:
                return _json(422, {"message": "image was never uploaded"})
            post = _create("linkedin", body["author"], body["commentary"], media)
            if fail == "timeout_after_send":
                raise httpx.ReadTimeout("sandbox: timeout after send", request=request)
            return httpx.Response(201, headers={"x-restli-id": post["id"]})
        if path == "/rest/posts" and request.method == "GET":
            author = request.url.params.get("author")
            els = [{"id": p["id"], "commentary": p["text"], "createdAt": int(p["created"] * 1000)}
                   for p in SANDBOX.posts["linkedin"] if p["author"] == author]
            return _json(200, {"elements": list(reversed(els))})
        if path.startswith("/rest/posts/"):
            pid = path.removeprefix("/rest/posts/")
            found = any(p["id"] == pid for p in SANDBOX.posts["linkedin"])
            return _json(200 if found else 404, {"id": pid} if found else {"message": "not found"})

    # ---- Meta Graph ----------------------------------------------------------------------
    if host == "graph.facebook.com":
        parts = [p for p in path.split("/") if p][1:]  # drop version segment
        if parts == ["oauth", "access_token"]:
            return _json(200, {"access_token": "fb-sandbox-user", "expires_in": 5184000})
        if parts == ["me", "permissions"]:
            if request.method == "DELETE":
                SANDBOX.revoked_tokens.add(token or "")
                return _json(200, {"success": True})
            return _json(200, {"data": [{"permission": p, "status": "granted"} for p in
                                        ("pages_show_list", "pages_manage_posts", "pages_read_engagement")]})
        if parts == ["me", "accounts"]:
            return _json(200, {"data": [{"id": "sandbox-page-1", "name": "Sandbox Page", "access_token":
                                         "fb-sandbox-page", "tasks": ["CREATE_CONTENT", "MANAGE"]}]})
        if len(parts) == 2 and parts[1] == "feed" and request.method == "POST":
            fail = _failure("facebook", request)
            if isinstance(fail, httpx.Response):
                return fail
            post = _create("facebook", parts[0], _form(request).get("message", ""))
            if fail == "timeout_after_send":
                raise httpx.ReadTimeout("sandbox: timeout after send", request=request)
            return _json(200, {"id": post["id"]})
        if len(parts) == 2 and parts[1] == "photos" and request.method == "POST":
            fail = _failure("facebook", request)
            if isinstance(fail, httpx.Response):
                return fail
            form = _form(request)
            post = _create("facebook", parts[0], form.get("message", ""), form.get("url"))
            if fail == "timeout_after_send":
                raise httpx.ReadTimeout("sandbox: timeout after send", request=request)
            return _json(200, {"id": f"photo-{post['id']}", "post_id": post["id"]})
        if len(parts) == 2 and parts[1] == "posts":
            data = [{"id": p["id"], "message": p["text"]} for p in SANDBOX.posts["facebook"] if p["author"] == parts[0]]
            return _json(200, {"data": list(reversed(data))})
        if len(parts) == 1:
            found = any(p["id"] == parts[0] for p in SANDBOX.posts["facebook"])
            if not found:
                return _json(404, {"error": {"message": "not found"}})
            return _json(200, {"id": parts[0], "shares": {"count": 2}, "reactions": {"summary": {"total_count": 11}},
                               "comments": {"summary": {"total_count": 3}}})

    # ---- X ------------------------------------------------------------------------------------
    if host == "api.x.com":
        if path == "/2/oauth2/token":
            return _json(200, {"access_token": "x-sandbox-user", "refresh_token": "x-sandbox-refresh",
                               "expires_in": 7200,
                               "scope": "tweet.read tweet.write users.read offline.access media.write"})
        if path == "/2/oauth2/revoke":
            SANDBOX.revoked_tokens.add(_form(request).get("token", ""))
            return _json(200, {"revoked": True})
        if path == "/2/users/me":
            return _json(200, {"data": {"id": "sandbox-user-1", "username": "sandbox_dev"}})
        if path == "/2/media/upload" and request.method == "POST":
            with SANDBOX.lock:
                n = next(SANDBOX.counter)
            SANDBOX.uploads.add(f"media-{n}")
            return _json(200, {"data": {"id": f"media-{n}"}})
        if path == "/2/tweets" and request.method == "POST":
            fail = _failure("x", request)
            if isinstance(fail, httpx.Response):
                return fail
            body = json.loads(request.content)
            media_ids = (body.get("media") or {}).get("media_ids") or []
            if any(m not in SANDBOX.uploads for m in media_ids):
                return _json(400, {"title": "Invalid media id"})
            post = _create("x", "sandbox-user-1", body["text"], media_ids[0] if media_ids else None)
            if fail == "timeout_after_send":
                raise httpx.ReadTimeout("sandbox: timeout after send", request=request)
            return _json(201, {"data": {"id": post["id"], "text": post["text"]}})
        if path.startswith("/2/users/") and path.endswith("/tweets"):
            uid = path.split("/")[3]
            data = [{"id": p["id"], "text": p["text"]} for p in SANDBOX.posts["x"] if p["author"] == uid]
            return _json(200, {"data": list(reversed(data))})
        if path.startswith("/2/tweets/"):
            tid = path.split("/")[3]
            found = any(p["id"] == tid for p in SANDBOX.posts["x"])
            if not found:
                return _json(200, {"errors": [{"title": "Not Found"}]})
            return _json(200, {"data": {"id": tid, "public_metrics": {"like_count": 7, "reply_count": 1,
                                                                      "retweet_count": 2, "impression_count": 240}}})
    # ---- photo hosts: any other GET serves a tiny JPEG so uploads can be exercised offline ------
    if request.method == "GET" and host and host.startswith("images."):
        return httpx.Response(200, content=b"\xff\xd8\xff\xe0sandbox-jpeg\xff\xd9", headers={"content-type": "image/jpeg"})
    return _json(404, {"message": f"sandbox: no route for {request.method} {host}{path}"})


def sandbox_transport() -> httpx.MockTransport:
    return httpx.MockTransport(handler)
