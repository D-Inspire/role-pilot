"""``schema.org/JobPosting`` from JSON-LD blocks — most ATS and career pages embed one for search engines."""

from __future__ import annotations

import html
import json
import re
from typing import Any

from app.core.text import strip_html
from app.ingestion.parser import to_datetime
from app.jobs.extract import ExtractedJob
from app.jobs.normalization import domain_of

_LD = re.compile(r"<script[^>]*type\s*=\s*[\"']application/ld\+json[\"'][^>]*>(.*?)</script>", re.I | re.S)
MAX_BLOCK = 500_000


def _postings(node: Any) -> list[dict[str, Any]]:
    if isinstance(node, list):
        return [p for n in node for p in _postings(n)]
    if not isinstance(node, dict):
        return []
    kind = node.get("@type")
    kinds = kind if isinstance(kind, list) else [kind]
    found = [node] if "JobPosting" in kinds else []
    return found + _postings(node.get("@graph", []))


def _text(v: Any) -> str:
    if isinstance(v, dict):
        v = v.get("name") or v.get("value") or ""
    if isinstance(v, list):
        return ", ".join(t for t in (_text(x) for x in v) if t)
    return str(v).strip() if v is not None else ""


def _place(loc: Any) -> str:
    if isinstance(loc, list):
        return "; ".join(p for p in (_place(x) for x in loc) if p)
    if not isinstance(loc, dict):
        return _text(loc)
    addr = loc.get("address")
    if isinstance(addr, dict):
        parts = [_text(addr.get(k)) for k in ("addressLocality", "addressRegion", "addressCountry")]
        return ", ".join(dict.fromkeys(p for p in parts if p))
    return _text(addr) or _text(loc.get("name"))


def _salary(s: Any) -> str | None:
    if not isinstance(s, dict):
        return _text(s) or None
    cur = _text(s.get("currency"))
    val = s.get("value")
    if isinstance(val, dict):
        lo, hi, one = val.get("minValue"), val.get("maxValue"), val.get("value")
        unit = _text(val.get("unitText")).lower()
        amount = f"{lo}–{hi}" if lo is not None and hi is not None else str(one if one is not None else lo or hi or "")
        out = " ".join(p for p in (cur, amount, f"per {unit}" if unit else "") if p)
        return out or None
    return " ".join(p for p in (cur, _text(val)) if p) or None


def extract(raw_html: str, url: str) -> ExtractedJob | None:
    for block in _LD.findall(raw_html or ""):
        if len(block) > MAX_BLOCK:
            continue
        try:
            data = json.loads(html.unescape(block.strip()) if "&quot;" in block else block.strip())
        except ValueError:
            continue
        for p in _postings(data):
            title = strip_html(_text(p.get("title")))
            desc = strip_html(html.unescape(_text(p.get("description"))))
            if not title or not desc:
                continue
            org = p.get("hiringOrganization")
            employer = strip_html(_text(org))
            org_url = _text(org.get("sameAs") or org.get("url")) if isinstance(org, dict) else ""
            location = _place(p.get("jobLocation"))
            eligibility = _place(p.get("applicantLocationRequirements"))
            remote = "remote" if "TELECOMMUTE" in _text(p.get("jobLocationType")).upper() else None
            ident = p.get("identifier")
            sources = {k: "jsonld" for k in ("title", "description_text")}
            if employer:
                sources["employer"] = "jsonld"
            return ExtractedJob(
                url=url, title=title[:500], employer=employer[:255], description_text=desc, method="jsonld",
                apply_url=_text(p.get("url")) or url, employer_domain=domain_of(org_url) if org_url else None,
                location_text=(f"{location} · open to: {eligibility}" if location and eligibility
                               else location or eligibility or None),
                employment_type=_text(p.get("employmentType")) or None,
                compensation_text=_salary(p.get("baseSalary")), remote_hint=remote,
                posted_at=to_datetime(_text(p.get("datePosted")) or None),
                deadline_at=to_datetime(_text(p.get("validThrough")) or None),
                external_id=_text(ident)[:255] or None, field_sources=sources)
    return None
