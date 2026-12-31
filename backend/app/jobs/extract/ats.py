"""Greenhouse and Lever job links: read the posting from their public, read-only job-board APIs.

These return clean structured data (the same APIs the discovery connectors use), so they beat scraping the page.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from urllib.parse import urlparse

from app.jobs.extract import ExtractedJob
from app.jobs.sources.connectors import GreenhouseBoardConnector, LeverPostingsConnector

Fetch = Callable[[str], str]  # url → response body (SSRF-safe fetch supplied by the caller)

_GH_HOSTS = ("boards.greenhouse.io", "job-boards.greenhouse.io", "job-boards.eu.greenhouse.io")
_GH_PATH = re.compile(r"^/([A-Za-z0-9_-]+)/jobs/(\d+)")
_LEVER_HOSTS = {"jobs.lever.co": "api.lever.co", "jobs.eu.lever.co": "api.eu.lever.co"}
_LEVER_PATH = re.compile(r"^/([A-Za-z0-9_.-]+)/([0-9a-f-]{36})")


def api_url(url: str) -> tuple[str, str] | None:
    """(provider, API URL) when the link is a recognised Greenhouse/Lever posting."""
    p = urlparse(url)
    host = (p.hostname or "").lower()
    if host in _GH_HOSTS and (m := _GH_PATH.match(p.path)):
        return "greenhouse", f"https://boards-api.greenhouse.io/v1/boards/{m.group(1)}/jobs/{m.group(2)}"
    if host in _LEVER_HOSTS and (m := _LEVER_PATH.match(p.path)):
        return "lever", f"https://{_LEVER_HOSTS[host]}/v0/postings/{m.group(1)}/{m.group(2)}"
    return None


def extract(url: str, fetch: Fetch) -> ExtractedJob | None:
    target = api_url(url)
    if target is None:
        return None
    provider, endpoint = target
    try:
        raw = json.loads(fetch(endpoint))
    except ValueError:
        return None
    if not isinstance(raw, dict):
        return None
    slug = endpoint.split("/")[-3]
    if provider == "greenhouse":
        raw["_board"] = slug
        nj = GreenhouseBoardConnector().normalize(raw)
    else:
        raw["_company"] = slug
        nj = LeverPostingsConnector().normalize(raw)
    if not nj.title or not nj.description_text:
        return None
    return ExtractedJob(
        url=nj.source_url or url, title=nj.title, employer=nj.employer_name, description_text=nj.description_text,
        method=provider, apply_url=nj.apply_url or url, location_text=nj.location_text,
        employment_type=nj.employment_type, remote_hint=nj.remote_hint, posted_at=nj.posted_at,
        external_id=nj.external_id, field_sources={k: provider for k in ("title", "employer", "description_text")})
