"""Authorized job-source connectors. Every connector starts **disabled** with terms review
``pending``; it can only be enabled after the review is recorded as approved (JOB-003).
See JOB_SOURCE_COMPLIANCE.md for terms, quotas and limitations of each source."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, ClassVar
from urllib.parse import urlparse

import feedparser
import httpx

from app.core.text import keyword_set, strip_html
from app.ingestion.parser import to_datetime
from app.jobs.sources.base import (
    CapabilityNotSupported,
    JobConnector,
    NormalizedJob,
    SearchPage,
    SearchQuery,
    SourceError,
    http_error,
)


def _matches(text: str, terms: list[str]) -> bool:
    if not terms:
        return True
    kw = keyword_set(text)
    lowered = text.lower()
    return any(t.lower() in lowered or keyword_set(t) <= kw for t in terms)


def _req(c: httpx.Client, url: str, **kw: Any) -> httpx.Response:
    try:
        r = c.get(url, **kw)
    except httpx.TimeoutException as exc:
        raise SourceError("timeout", "Source timed out", True) from exc
    except httpx.TransportError as exc:
        raise SourceError("network", "Network error contacting source", True) from exc
    if r.status_code != 200:
        raise http_error(r)
    return r


class RemotiveConnector(JobConnector):
    """Remotive public remote-jobs API. Terms require attribution/link-back and low request
    rates (they ask clients not to poll more than a few times per day)."""

    provider_key = "remotive"
    display_name = "Remotive (public API)"
    terms_url = "https://remotive.com/remote-jobs/api-documentation"
    rate_limit_policy: ClassVar[dict[str, Any]] = {"min_interval_seconds": 6 * 3600, "max_runs_per_day": 4}
    CAPABILITIES: ClassVar[dict[str, bool]] = {"search": True, "detail": False, "alerts": False, "saved_jobs": False,
                                               "submit_application": False}

    def search(self, query: SearchQuery, cursor: str | None) -> SearchPage:
        with self.client() as c:
            r = _req(c, "https://remotive.com/api/remote-jobs",
                     params={"search": " ".join(query.terms[:3]), "limit": query.limit})
        data = r.json()
        if not isinstance(data, dict) or not isinstance(data.get("jobs"), list):
            raise SourceError("malformed", "Unexpected payload from Remotive", False)
        return SearchPage(records=[j for j in data["jobs"] if isinstance(j, dict)], next_cursor=None)

    def normalize(self, raw: dict[str, Any]) -> NormalizedJob:
        loc = str(raw.get("candidate_required_location") or "")
        return NormalizedJob(
            external_id=str(raw.get("id")), source_url=str(raw.get("url")), apply_url=str(raw.get("url")),
            employer_name=str(raw.get("company_name") or "Unknown employer"), title=str(raw.get("title") or ""),
            description_text=strip_html(str(raw.get("description") or "")), location_text=loc or None,
            eligibility_text=loc or None, employment_type=str(raw.get("job_type") or "") or None,
            compensation_text=str(raw.get("salary") or "") or None, posted_at=to_datetime(raw.get("publication_date")),
            remote_hint="remote", excerpt=strip_html(str(raw.get("description") or ""))[:400],
            metadata={"category": raw.get("category"), "attribution": "Jobs provided by Remotive"})


class GreenhouseBoardConnector(JobConnector):
    """Greenhouse Job Board API (public, read-only, per employer board token)."""

    provider_key = "greenhouse"
    display_name = "Employer career pages (Greenhouse Job Board API)"
    connector_type = "employer_career_page"
    terms_url = "https://developers.greenhouse.io/job-board.html"
    rate_limit_policy: ClassVar[dict[str, Any]] = {"min_interval_seconds": 3600}
    CAPABILITIES: ClassVar[dict[str, bool]] = {"search": True, "detail": True, "alerts": False, "saved_jobs": False,
                                               "submit_application": False}

    def search(self, query: SearchQuery, cursor: str | None) -> SearchPage:
        boards: list[str] = list(self.config.get("boards", []))
        start = int(cursor or 0)
        records: list[dict[str, Any]] = []
        with self.client() as c:
            for board in boards[start:start + 10]:
                r = _req(c, f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs", params={"content": "true"})
                for j in r.json().get("jobs", []):
                    j["_board"] = board
                    text = f"{j.get('title', '')} {j.get('location', {}).get('name', '')}"
                    if _matches(text + " " + strip_html(j.get("content", ""))[:2000], query.terms):
                        records.append(j)
        nxt = str(start + 10) if start + 10 < len(boards) else None
        return SearchPage(records=records, next_cursor=nxt)

    def get_job(self, external_id: str) -> dict[str, Any] | None:
        board, _, jid = external_id.partition(":")
        with self.client() as c:
            r = c.get(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs/{jid}")
        return r.json() if r.status_code == 200 else None

    def normalize(self, raw: dict[str, Any]) -> NormalizedJob:
        import html as _html

        content = strip_html(_html.unescape(str(raw.get("content") or "")))
        loc = (raw.get("location") or {}).get("name")
        url = str(raw.get("absolute_url") or "")
        return NormalizedJob(
            external_id=f"{raw.get('_board')}:{raw.get('id')}", source_url=url, apply_url=url,
            employer_name=str(raw.get("company_name") or raw.get("_board") or "Unknown employer").title(),
            title=str(raw.get("title") or ""), description_text=content, location_text=loc, eligibility_text=loc,
            posted_at=to_datetime(raw.get("updated_at")), excerpt=content[:400])


class LeverPostingsConnector(JobConnector):
    """Lever Postings API (public, read-only, per company)."""

    provider_key = "lever"
    display_name = "Employer career pages (Lever Postings API)"
    connector_type = "employer_career_page"
    terms_url = "https://github.com/lever/postings-api"
    rate_limit_policy: ClassVar[dict[str, Any]] = {"min_interval_seconds": 3600}
    CAPABILITIES: ClassVar[dict[str, bool]] = {"search": True, "detail": True, "alerts": False, "saved_jobs": False,
                                               "submit_application": False}

    def search(self, query: SearchQuery, cursor: str | None) -> SearchPage:
        records: list[dict[str, Any]] = []
        with self.client() as c:
            for company in self.config.get("companies", [])[:20]:
                r = _req(c, f"https://api.lever.co/v0/postings/{company}", params={"mode": "json"})
                for p in r.json():
                    p["_company"] = company
                    if _matches(f"{p.get('text', '')} {p.get('descriptionPlain', '')[:2000]}", query.terms):
                        records.append(p)
        return SearchPage(records=records)

    def normalize(self, raw: dict[str, Any]) -> NormalizedJob:
        cats = raw.get("categories") or {}
        desc = str(raw.get("descriptionPlain") or "")
        lists = raw.get("lists") or []
        for lst in lists:
            desc += f"\n\n{lst.get('text', '')}\n" + strip_html(str(lst.get("content", "")))
        created = raw.get("createdAt")
        return NormalizedJob(
            external_id=f"{raw.get('_company')}:{raw.get('id')}", source_url=str(raw.get("hostedUrl") or ""),
            apply_url=str(raw.get("applyUrl") or raw.get("hostedUrl") or ""),
            employer_name=str(raw.get("_company") or "Unknown employer").title(), title=str(raw.get("text") or ""),
            description_text=desc, location_text=cats.get("location"), eligibility_text=cats.get("location"),
            employment_type=cats.get("commitment"), remote_hint=str(raw.get("workplaceType") or "") or None,
            posted_at=datetime.fromtimestamp(created / 1000, tz=UTC) if isinstance(created, int | float) else None,
            excerpt=desc[:400])


class RSSFeedConnector(JobConnector):
    """Generic RSS/Atom job feeds that the publisher explicitly offers for syndication."""

    provider_key = "rss"
    display_name = "Job board RSS feeds (publisher-provided)"
    connector_type = "rss"
    rate_limit_policy: ClassVar[dict[str, Any]] = {"min_interval_seconds": 3600}
    CAPABILITIES: ClassVar[dict[str, bool]] = {"search": True, "detail": False, "alerts": True, "saved_jobs": False,
                                               "submit_application": False}

    def search(self, query: SearchQuery, cursor: str | None) -> SearchPage:
        records: list[dict[str, Any]] = []
        with self.client() as c:
            for feed_url in self.config.get("feeds", [])[:20]:
                r = _req(c, feed_url)
                feed = feedparser.parse(r.text)
                for e in feed.entries:
                    rec = {"title": e.get("title", ""), "link": e.get("link", ""), "summary": e.get("summary", ""),
                           "published": e.get("published", ""), "id": e.get("id") or e.get("link"),
                           "feed": urlparse(feed_url).hostname}
                    if _matches(rec["title"] + " " + strip_html(rec["summary"])[:2000], query.terms):
                        records.append(rec)
        return SearchPage(records=records)

    def normalize(self, raw: dict[str, Any]) -> NormalizedJob:
        title = str(raw.get("title") or "")
        employer, _, role = title.partition(":")
        if not role:
            employer, role = "Unknown employer", title
        desc = strip_html(str(raw.get("summary") or ""))
        published = None
        if raw.get("published"):
            import email.utils

            try:
                published = email.utils.parsedate_to_datetime(raw["published"])
            except (TypeError, ValueError):
                published = to_datetime(raw["published"])
        return NormalizedJob(external_id=str(raw.get("id")), source_url=str(raw.get("link")),
                             apply_url=str(raw.get("link")), employer_name=employer.strip(), title=role.strip(),
                             description_text=desc, posted_at=published, excerpt=desc[:400],
                             metadata={"feed": raw.get("feed")})


class ManualURLConnector(JobConnector):
    """User pastes a listing URL (and optionally its text). Fetched with SSRF protection; the
    listing remains 'unverified' until checked."""

    provider_key = "manual"
    display_name = "Manual URL / pasted listing"
    connector_type = "manual"
    rate_limit_policy: ClassVar[dict[str, Any]] = {"min_interval_seconds": 0}
    CAPABILITIES: ClassVar[dict[str, bool]] = {"search": False, "detail": True, "alerts": False, "saved_jobs": False,
                                               "submit_application": False}

    def fetch(self, url: str, pasted_text: str | None, title: str | None, employer: str | None,
              resolve: bool = True) -> dict[str, Any]:
        from app.jobs.safe_fetch import safe_get, validate_url

        validate_url(url, resolve=resolve)
        text, page_title = strip_html(pasted_text or ""), strip_html(title or "")
        if not pasted_text:
            final, ctype, body = safe_get(url, transport=self.transport, resolve=resolve)
            url = final
            if "<title>" in body.lower():
                start = body.lower().find("<title>") + 7
                page_title = page_title or strip_html(body[start:body.lower().find("</title>", start)])[:300]
            text = strip_html(body)
        return {"url": url, "title": page_title or "Untitled listing",
                "employer": strip_html(employer) if employer else None, "text": text}

    def normalize(self, raw: dict[str, Any]) -> NormalizedJob:
        host = (urlparse(raw["url"]).hostname or "").removeprefix("www.")
        employer = raw.get("employer") or host.split(".")[0].title()
        return NormalizedJob(external_id=None, source_url=raw["url"], apply_url=raw["url"], employer_name=employer,
                             title=raw["title"], description_text=raw["text"], excerpt=raw["text"][:400],
                             metadata={"manual": True})


class FixtureConnector(JobConnector):
    """Bundled sample listings for development/tests. Clearly labelled as sample data."""

    provider_key = "fixture"
    display_name = "Sample listings (development fixture)"
    connector_type = "fixture"
    rate_limit_policy: ClassVar[dict[str, Any]] = {"min_interval_seconds": 0}
    CAPABILITIES: ClassVar[dict[str, bool]] = {"search": True, "detail": True, "alerts": False, "saved_jobs": False,
                                               "submit_application": False}

    def _records(self) -> list[dict[str, Any]]:
        path = Path(self.config.get("path") or Path(__file__).parent.parent / "fixtures" / "jobs.json")
        return list(json.loads(path.read_text(encoding="utf-8")))

    def search(self, query: SearchQuery, cursor: str | None) -> SearchPage:
        recs = [r for r in self._records() if _matches(f"{r['title']} {r['description']}", query.terms)]
        return SearchPage(records=recs)

    def get_job(self, external_id: str) -> dict[str, Any] | None:
        return next((r for r in self._records() if r["id"] == external_id), None)

    def normalize(self, raw: dict[str, Any]) -> NormalizedJob:
        now = datetime.now(UTC)
        from datetime import timedelta

        return NormalizedJob(
            external_id=raw["id"], source_url=raw["url"], apply_url=raw.get("apply_url", raw["url"]),
            employer_name=raw["employer"], employer_domain=raw.get("employer_domain"), title=raw["title"],
            description_text=raw["description"], location_text=raw.get("location"),
            eligibility_text=raw.get("location"), employment_type=raw.get("employment_type"),
            seniority=raw.get("seniority"), compensation_text=raw.get("salary"),
            posted_at=now - timedelta(days=raw["days_ago"]) if "days_ago" in raw else None,
            deadline_at=now + timedelta(days=raw["deadline_in_days"]) if "deadline_in_days" in raw else None,
            remote_hint=raw.get("remote"), excerpt=raw["description"][:400], metadata={"sample_data": True})


class UnverifiedPlatformConnector(JobConnector):
    """Placeholder for platforms where third-party job search/apply access is NOT confirmed
    (LinkedIn Jobs, X). All capabilities are disabled — never simulated (§B.3.5)."""

    connector_type = "unverified_platform"
    CAPABILITIES: ClassVar[dict[str, bool]] = {"search": False, "detail": False, "alerts": False, "saved_jobs": False,
                                               "submit_application": False}

    def health_check(self) -> tuple[bool, str]:
        return False, "No authorized API access confirmed; use saved alerts or paste listing URLs manually"


class LinkedInJobsConnector(UnverifiedPlatformConnector):
    provider_key = "linkedin_jobs"
    display_name = "LinkedIn Jobs (no authorized access — manual URL only)"
    terms_url = "https://www.linkedin.com/legal/l/api-terms-of-use"


class XJobsConnector(UnverifiedPlatformConnector):
    provider_key = "x_jobs"
    display_name = "X job posts (no authorized access — manual URL only)"
    terms_url = "https://developer.x.com/en/developer-terms/agreement-and-policy"


CONNECTORS: dict[str, type[JobConnector]] = {c.provider_key: c for c in (
    RemotiveConnector, GreenhouseBoardConnector, LeverPostingsConnector, RSSFeedConnector, ManualURLConnector,
    FixtureConnector, LinkedInJobsConnector, XJobsConnector)}


def connector_for(provider_key: str, config: dict[str, Any] | None = None,
                  transport: httpx.BaseTransport | None = None) -> JobConnector:
    cls = CONNECTORS.get(provider_key)
    if cls is None:
        raise CapabilityNotSupported(f"connector:{provider_key}")
    return cls(config=config, transport=transport)
