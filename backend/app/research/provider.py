"""Research provider abstraction (FR-030/031).

Providers return ``SourceDocument`` records; everything they return is untrusted web
content and is sanitised before storage. Available providers:

* ``fixture``     — bundled *sample* sources for offline development and tests. Clearly
                    labelled as sample data; never presented as current news.
* ``hackernews``  — Hacker News Search API by Algolia (official, public, no key).
* ``arxiv``       — arXiv API (official; ≤1 request / 3 s per their terms).
* ``brave``       — Brave Search API (requires BRAVE_API_KEY and an accepted plan/terms).
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Protocol
from urllib.parse import urlparse

import feedparser
import httpx

from app.core.config import get_settings
from app.core.text import keyword_set, sanitize_untrusted, strip_html

USER_AGENT = "RolePilot/1.1 (+https://github.com/rolepilot; research bot; respects robots and API terms)"


@dataclass
class SourceDocument:
    url: str
    title: str
    snippet: str
    provider: str
    publisher: str | None = None
    published_at: datetime | None = None
    discussion_signal: float = 0.0  # 0..1, e.g. normalised comment count
    reliability_hint: str | None = None  # only honoured for the labelled fixture provider
    extra: dict[str, str] = field(default_factory=dict)

    @property
    def domain(self) -> str:
        return (urlparse(self.url).hostname or "").lower().removeprefix("www.")


class ResearchProvider(Protocol):
    name: str

    def search(self, query: str, limit: int = 10) -> list[SourceDocument]: ...


def _clean(doc: SourceDocument) -> SourceDocument:
    doc.title = sanitize_untrusted(strip_html(doc.title), 500)
    doc.snippet = sanitize_untrusted(strip_html(doc.snippet), 1500)
    return doc


class FixtureResearchProvider:
    name = "fixture"

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or Path(__file__).parent / "fixtures" / "sources.json"

    def search(self, query: str, limit: int = 10) -> list[SourceDocument]:
        records = json.loads(self.path.read_text(encoding="utf-8"))
        q = keyword_set(query)
        now = datetime.now(UTC)
        scored: list[tuple[int, SourceDocument]] = []
        for r in records:
            text_kw = keyword_set(r["title"] + " " + r["snippet"] + " " + " ".join(r.get("tags", [])))
            overlap = len(q & text_kw)
            if overlap == 0:
                continue
            published = now - timedelta(days=float(r.get("days_ago", 10))) if "days_ago" in r else None
            scored.append((overlap, _clean(SourceDocument(
                url=r["url"], title=r["title"], snippet=r["snippet"], provider=self.name,
                publisher=r.get("publisher", "Sample source"), published_at=published,
                discussion_signal=float(r.get("discussion", 0.3)), reliability_hint=r.get("reliability"),
                extra={"sample_data": "true"},
            ))))
        scored.sort(key=lambda x: -x[0])
        return [d for _, d in scored[:limit]]


class HackerNewsProvider:
    name = "hackernews"

    def __init__(self, transport: httpx.BaseTransport | None = None) -> None:
        self._client = httpx.Client(base_url="https://hn.algolia.com/api/v1", transport=transport,
                                    timeout=get_settings().research_timeout_seconds,
                                    headers={"User-Agent": USER_AGENT})

    def search(self, query: str, limit: int = 10) -> list[SourceDocument]:
        since = int((datetime.now(UTC) - timedelta(days=30)).timestamp())
        r = self._client.get("/search", params={"query": query, "tags": "story", "hitsPerPage": limit,
                                                "numericFilters": f"created_at_i>{since}"})
        r.raise_for_status()
        docs: list[SourceDocument] = []
        for hit in r.json().get("hits", []):
            url = hit.get("url") or f"https://news.ycombinator.com/item?id={hit.get('objectID')}"
            if not str(url).startswith(("http://", "https://")):
                continue
            comments = float(hit.get("num_comments") or 0)
            docs.append(_clean(SourceDocument(
                url=url, title=hit.get("title") or "", snippet=hit.get("story_text") or hit.get("title") or "",
                provider=self.name, publisher=urlparse(url).hostname,
                published_at=datetime.fromtimestamp(hit["created_at_i"], tz=UTC) if hit.get("created_at_i") else None,
                discussion_signal=min(1.0, comments / 200.0),
                extra={"hn_id": str(hit.get("objectID")), "points": str(hit.get("points") or 0)},
            )))
        return docs


class ArxivProvider:
    name = "arxiv"
    _last_call = 0.0

    def __init__(self, transport: httpx.BaseTransport | None = None) -> None:
        self._client = httpx.Client(transport=transport, timeout=get_settings().research_timeout_seconds,
                                    headers={"User-Agent": USER_AGENT})

    def search(self, query: str, limit: int = 10) -> list[SourceDocument]:
        wait = 3.0 - (time.monotonic() - ArxivProvider._last_call)
        if wait > 0:
            time.sleep(wait)  # arXiv terms: no more than one request every three seconds
        ArxivProvider._last_call = time.monotonic()
        r = self._client.get("https://export.arxiv.org/api/query",
                             params={"search_query": f"all:{query}", "sortBy": "submittedDate",
                                     "sortOrder": "descending", "max_results": limit})
        r.raise_for_status()
        feed = feedparser.parse(r.text)
        docs = []
        for e in feed.entries:
            published = None
            if getattr(e, "published_parsed", None):
                published = datetime(*e.published_parsed[:6]).replace(tzinfo=UTC)
            docs.append(_clean(SourceDocument(url=e.link, title=e.title, snippet=getattr(e, "summary", ""),
                                              provider=self.name, publisher="arXiv", published_at=published)))
        return docs


class BraveSearchProvider:
    name = "brave"

    def __init__(self, transport: httpx.BaseTransport | None = None) -> None:
        s = get_settings()
        assert s.brave_api_key is not None
        self._client = httpx.Client(base_url="https://api.search.brave.com/res/v1", transport=transport,
                                    timeout=s.research_timeout_seconds,
                                    headers={"X-Subscription-Token": s.brave_api_key.get_secret_value(),
                                             "Accept": "application/json"})

    def search(self, query: str, limit: int = 10) -> list[SourceDocument]:
        r = self._client.get("/web/search", params={"q": query, "count": limit, "freshness": "pm"})
        r.raise_for_status()
        docs = []
        for item in (r.json().get("web") or {}).get("results", []):
            published = None
            if item.get("page_age"):
                try:
                    published = datetime.fromisoformat(item["page_age"].replace("Z", "+00:00"))
                    if published.tzinfo is None:
                        published = published.replace(tzinfo=UTC)
                except ValueError:
                    published = None
            docs.append(_clean(SourceDocument(url=item["url"], title=item.get("title", ""),
                                              snippet=item.get("description", ""), provider=self.name,
                                              publisher=(item.get("profile") or {}).get("name"),
                                              published_at=published)))
        return docs


def get_providers() -> list[ResearchProvider]:
    s = get_settings()
    providers: list[ResearchProvider] = []
    for name in s.research_providers:
        if name == "fixture":
            providers.append(FixtureResearchProvider())
        elif name == "hackernews":
            providers.append(HackerNewsProvider())
        elif name == "arxiv":
            providers.append(ArxivProvider())
        elif name == "brave" and s.brave_api_key:
            providers.append(BraveSearchProvider())
    return providers or [FixtureResearchProvider()]
