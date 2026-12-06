"""Common social adapter interface (§12.4) and normalised errors.

Every adapter talks to the platform's *official* API over ``httpx``. In ``sandbox`` mode the
same adapter code runs against an in-process simulator (``sandbox.py``) through an httpx
transport, so publishing, retries and reconciliation can be exercised safely end-to-end.
"""

from __future__ import annotations

import base64
import hashlib
import secrets
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import TYPE_CHECKING, Any

import httpx

from app.core.config import get_settings

if TYPE_CHECKING:
    from app.integrations.app_credentials import AppCredentials

ERROR_CATEGORIES = ("auth", "permission", "rate_limited", "validation", "transient", "uncertain",
                    "not_supported", "unknown")


class PublishError(Exception):
    """Normalised error that keeps the underlying diagnostics (status, body excerpt, headers)."""

    def __init__(self, category: str, code: str, message: str, *, diagnostics: dict[str, Any] | None = None,
                 retry_after: int | None = None, request_sent: bool = False) -> None:
        super().__init__(message)
        assert category in ERROR_CATEGORIES
        self.category = category
        self.code = code
        self.message = message
        self.diagnostics = diagnostics or {}
        self.retry_after = retry_after
        self.request_sent = request_sent


@dataclass
class TokenBundle:
    access_token: str
    refresh_token: str | None = None
    expires_in: int | None = None
    scopes: list[str] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class AccountIdentity:
    external_id: str
    display_name: str
    account_type: str
    granted_scopes: list[str]
    access_token: str | None = None  # e.g. Facebook Page tokens differ from the user token


@dataclass
class PublishResult:
    external_id: str
    url: str | None
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class Capabilities:
    publish_text: bool = True
    threads: bool = False
    media: bool = False
    metrics: bool = False
    reconcile: bool = True
    account_selection: bool = False


def pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)[:96]
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    return verifier, challenge


def diagnostics_from(resp: httpx.Response) -> dict[str, Any]:
    keep = ("x-li-uuid", "x-restli-id", "x-fb-trace-id", "x-fb-request-id", "x-rate-limit-remaining",
            "x-rate-limit-reset", "retry-after", "x-transaction-id")
    return {"status": resp.status_code, "body_excerpt": resp.text[:500],
            "headers": {k: v for k, v in resp.headers.items() if k.lower() in keep}}


def classify_response(resp: httpx.Response, sent: bool = True) -> PublishError:
    diag = diagnostics_from(resp)
    retry_after = None
    if resp.headers.get("retry-after", "").isdigit():
        retry_after = int(resp.headers["retry-after"])
    if resp.status_code == 401:
        return PublishError("auth", "unauthorized", "Authorization expired or revoked", diagnostics=diag)
    if resp.status_code == 403:
        return PublishError("permission", "forbidden", "Missing permission for this action", diagnostics=diag)
    if resp.status_code == 429:
        return PublishError("rate_limited", "rate_limited", "Platform rate limit reached", diagnostics=diag,
                            retry_after=retry_after or 900)
    if resp.status_code in (400, 409, 413, 422):
        return PublishError("validation", f"http_{resp.status_code}", "Platform rejected the content",
                            diagnostics=diag)
    if resp.status_code >= 500:
        # A 5xx after the request reached the platform may still have created the post.
        return PublishError("uncertain" if sent else "transient", f"http_{resp.status_code}",
                            "Platform error — outcome must be reconciled", diagnostics=diag, request_sent=sent)
    return PublishError("unknown", f"http_{resp.status_code}", "Unexpected platform response", diagnostics=diag)


class SocialAdapter(ABC):
    platform: str = ""
    required_scopes: tuple[str, ...] = ()
    capabilities = Capabilities()

    def __init__(self, transport: httpx.BaseTransport | None = None, *, sandbox: bool | None = None,
                 credentials: AppCredentials | None = None) -> None:
        """``sandbox`` defaults to the global INTEGRATIONS_MODE; an account connected with the user's own developer
        app is always live. ``credentials`` are that user's app (else the operator's shared app is used)."""
        s = get_settings()
        self.sandbox = (s.integrations_mode == "sandbox") if sandbox is None else sandbox
        if transport is None and self.sandbox:
            from app.integrations.sandbox import sandbox_transport

            transport = sandbox_transport()
        self._transport = transport
        self.credentials = credentials

    def _app(self) -> AppCredentials | None:
        from app.integrations.app_credentials import shared_credentials

        return self.credentials or shared_credentials(self.platform)

    @property
    def client_id(self) -> str:
        app = self._app()
        return app.client_id if app else ("sandbox-app" if self.platform == "facebook" else "sandbox-client")

    @property
    def client_secret(self) -> str | None:
        app = self._app()
        return app.client_secret if app else None

    def client(self, token: str | None = None, **kw: Any) -> httpx.Client:
        headers = dict(kw.pop("headers", {}))
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return httpx.Client(transport=self._transport, timeout=20.0, headers=headers, **kw)

    def redirect_uri(self) -> str:
        return f"{get_settings().api_base_url}/api/v1/integrations/{self.platform}/callback"

    # --- §12.4 interface ---------------------------------------------------------------
    @abstractmethod
    def authorize(self, state: str, code_challenge: str) -> str: ...

    @abstractmethod
    def exchange_code(self, code: str, code_verifier: str) -> TokenBundle: ...

    @abstractmethod
    def verify_connection(self, token: TokenBundle) -> list[AccountIdentity]: ...

    def validate_content(self, text: str, thread_parts: list[str]) -> list[str]:
        from app.content.platform_adapters import validate

        return validate(self.platform, text, [], thread_parts)

    @abstractmethod
    def publish(self, access_token: str, account_external_id: str, text: str, thread_parts: list[str],
                idempotency_key: str, image: dict[str, Any] | None = None) -> PublishResult:
        """Publish the approved text, plus the approved photo when ``image`` is given."""

    def fetch_image(self, url: str) -> tuple[bytes, str]:
        """Download the approved photo for upload: public https hosts only, images only, size-capped.

        Failing here means nothing was posted, but retrying won't help either, so it is reported as a
        validation error asking the user to change or remove the photo.
        """
        from app.jobs.safe_fetch import UnsafeURL, validate_url

        def unavailable(reason: str) -> PublishError:
            return PublishError("validation", "image_unavailable",
                                f"The photo could not be used ({reason}). Change or remove it, then approve again.")

        max_bytes = get_settings().image_max_bytes
        try:
            if not self.sandbox:
                validate_url(url)
            with httpx.Client(transport=self._transport, timeout=20.0, follow_redirects=False) as c, \
                    c.stream("GET", url) as r:
                if r.status_code != 200:
                    raise unavailable(f"HTTP {r.status_code}")
                ctype = r.headers.get("content-type", "").split(";")[0].strip().lower()
                if ctype not in ("image/jpeg", "image/png", "image/gif", "image/webp"):
                    raise unavailable("not a supported image type")
                data = b""
                for chunk in r.iter_bytes():
                    data += chunk
                    if len(data) > max_bytes:
                        raise unavailable("file is too large")
        except UnsafeURL as exc:
            raise unavailable("address not allowed") from exc
        except httpx.HTTPError as exc:
            raise PublishError("transient", "image_download_failed", "Could not download the photo yet",
                               request_sent=False) from exc
        return data, ctype

    @abstractmethod
    def get_publication_status(self, access_token: str, external_id: str) -> str: ...

    @abstractmethod
    def find_publication(self, access_token: str, account_external_id: str, text: str,
                         since: datetime) -> PublishResult | None:
        """Reconciliation: look for a post with this exact text created since ``since``."""

    def fetch_available_metrics(self, access_token: str, external_id: str) -> dict[str, float]:
        raise PublishError("not_supported", "metrics_not_supported",
                           f"Metrics are not available for {self.platform} with current permissions")

    @abstractmethod
    def revoke_connection(self, token: TokenBundle) -> None: ...
