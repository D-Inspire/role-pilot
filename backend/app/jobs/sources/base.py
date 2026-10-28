"""Job source connector contract (§B.3.4).

``capabilities()``, ``health_check()``, ``search(query, cursor)``, ``get_job(external_id)``,
``normalize(raw)`` and optional ``submit_application`` — which is **disabled by default** and
must be explicitly declared. Unsupported capabilities are disabled, never simulated (JOB-004).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, ClassVar

import httpx


class SourceError(Exception):
    def __init__(self, code: str, message: str, retryable: bool = False, retry_after: int | None = None) -> None:
        super().__init__(message)
        self.code, self.message, self.retryable, self.retry_after = code, message, retryable, retry_after


class CapabilityNotSupported(SourceError):
    def __init__(self, capability: str) -> None:
        super().__init__("not_supported", f"Capability '{capability}' is not supported by this source")


@dataclass
class SearchQuery:
    terms: list[str]
    remote_only: bool = True
    limit: int = 50


@dataclass
class SearchPage:
    records: list[dict[str, Any]]
    next_cursor: str | None = None


@dataclass
class NormalizedJob:
    external_id: str | None
    source_url: str
    apply_url: str | None
    employer_name: str
    title: str
    description_text: str
    employer_domain: str | None = None
    location_text: str | None = None
    eligibility_text: str | None = None
    employment_type: str | None = None
    seniority: str | None = None
    compensation_text: str | None = None
    posted_at: datetime | None = None
    deadline_at: datetime | None = None
    remote_hint: str | None = None
    excerpt: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


class JobConnector:
    provider_key: ClassVar[str] = ""
    display_name: ClassVar[str] = ""
    connector_type: ClassVar[str] = "api"
    terms_url: ClassVar[str | None] = None
    documentation: ClassVar[dict[str, str]] = {}
    rate_limit_policy: ClassVar[dict[str, Any]] = {"min_interval_seconds": 60}
    CAPABILITIES: ClassVar[dict[str, bool]] = {"search": False, "detail": False, "alerts": False,
                                               "saved_jobs": False, "submit_application": False}

    def __init__(self, config: dict[str, Any] | None = None, transport: httpx.BaseTransport | None = None) -> None:
        self.config = config or {}
        self.transport = transport

    def client(self) -> httpx.Client:
        from app.jobs.safe_fetch import USER_AGENT

        return httpx.Client(transport=self.transport, timeout=15.0, headers={"User-Agent": USER_AGENT})

    def capabilities(self) -> dict[str, bool]:
        return dict(self.CAPABILITIES)

    def health_check(self) -> tuple[bool, str]:
        return True, "ok"

    def search(self, query: SearchQuery, cursor: str | None) -> SearchPage:
        raise CapabilityNotSupported("search")

    def get_job(self, external_id: str) -> dict[str, Any] | None:
        raise CapabilityNotSupported("detail")

    def normalize(self, raw: dict[str, Any]) -> NormalizedJob:
        raise NotImplementedError

    def submit_application(self, *args: Any, **kwargs: Any) -> Any:
        raise CapabilityNotSupported("submit_application")


def http_error(resp: httpx.Response) -> SourceError:
    if resp.status_code == 429:
        ra = resp.headers.get("retry-after", "")
        return SourceError("rate_limited", "Source rate limit reached", True, int(ra) if ra.isdigit() else 600)
    if resp.status_code in (401, 403):
        return SourceError("unauthorized", "Source rejected our credentials or access", False)
    if resp.status_code >= 500:
        return SourceError(f"http_{resp.status_code}", "Source is temporarily unavailable", True)
    return SourceError(f"http_{resp.status_code}", "Unexpected response from source", False)
