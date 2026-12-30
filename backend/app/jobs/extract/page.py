"""Fallback for pages without structured data: meta tags for the title/employer, the main content for the text."""

from __future__ import annotations

import html
import re

from app.core.text import strip_html
from app.jobs.extract import ExtractedJob
from app.jobs.normalization import domain_of

_META = re.compile(r"<meta\s+[^>]*>", re.I)
_ATTR = re.compile(r"""(\w[\w:-]*)\s*=\s*("[^"]*"|'[^']*')""")
_TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)
_H1 = re.compile(r"<h1[^>]*>(.*?)</h1>", re.I | re.S)
_MAIN = re.compile(r"<(main|article)\b[^>]*>(.*?)</\1>", re.I | re.S)
_TITLE_SUFFIX = re.compile(r"\s*[|–—-]\s*[^|–—-]{2,60}$")  # "Senior Engineer | Acme Careers"


def _meta(raw: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for tag in _META.findall(raw):
        attrs = {k.lower(): html.unescape(v[1:-1]) for k, v in _ATTR.findall(tag)}
        key = (attrs.get("property") or attrs.get("name") or "").lower()
        if key and "content" in attrs and key not in out:
            out[key] = attrs["content"].strip()
    return out


def employer_from_domain(url: str) -> str:
    host = domain_of(url) or ""
    parts = [p for p in host.split(".") if p not in ("careers", "jobs", "apply", "boards", "work")]
    return (parts[0] if parts else host).replace("-", " ").title() or "Unknown employer"


def extract(raw_html: str, url: str) -> ExtractedJob:
    meta = _meta(raw_html)
    sources: dict[str, str] = {}
    title = meta.get("og:title") or meta.get("twitter:title") or ""
    if title:
        sources["title"] = "page_meta"
    else:
        h1 = _H1.search(raw_html)
        t = _TITLE.search(raw_html)
        title = strip_html(h1.group(1)) if h1 else _TITLE_SUFFIX.sub("", strip_html(t.group(1))) if t else ""
        sources["title"] = "page_heading" if title else "missing"
    employer = meta.get("og:site_name", "")
    sources["employer"] = "page_meta" if employer else "domain"
    main = max((m.group(2) for m in _MAIN.finditer(raw_html)), key=len, default="")
    text = strip_html(main) if len(strip_html(main)) >= 300 else strip_html(raw_html)
    sources["description_text"] = "page_main" if main and text == strip_html(main) else "page_text"
    return ExtractedJob(url=url, title=strip_html(title)[:500] or "Untitled listing",
                        employer=strip_html(employer)[:255] or employer_from_domain(url), description_text=text,
                        method="html", apply_url=url, field_sources=sources)
