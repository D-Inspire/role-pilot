"""Normalisation of job records (JOB-006): canonical URLs, dates, compensation, remote status,
location eligibility (the employer's *exact wording* is preserved), requirements and skills."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from app.core.config import get_settings
from app.core.taxonomy import find_skills
from app.core.text import (
    content_hash,
    detect_injection,
    fingerprint,
    normalize_ws,
    sanitize_untrusted,
    strip_html,
)
from app.jobs.sources.base import NormalizedJob

TRACKING_PARAMS = re.compile(r"^(utm_.*|gh_src|ref|referrer|source|src|fbclid|gclid|mc_.*|lever-source.*|trk.*)$",
                             re.IGNORECASE)

REGION_ALIASES: dict[str, tuple[str, ...]] = {
    "worldwide": ("worldwide", "anywhere", "global", "work from anywhere", "fully distributed", "any location"),
    "emea": ("emea", "europe, middle east", "europe, the middle east"),
    "europe": ("europe", "european union", " eu ", "eu-based", "eea"),
    "uk": ("united kingdom", " uk ", "uk only", "uk-based", "britain"),
    "africa": ("africa", "african"),
    "nigeria": ("nigeria", "lagos", "abuja"),
    "kenya": ("kenya", "nairobi"),
    "ghana": ("ghana", "accra"),
    "south_africa": ("south africa",),
    "us": ("united states", " usa", "us only", "u.s.", "us-based", " us ", "(us)", "us time zones", "americans"),
    "canada": ("canada", "canadian"),
    "north_america": ("north america",),
    "latam": ("latam", "latin america", "south america"),
    "americas": ("americas",),
    "apac": ("apac", "asia-pacific", "asia pacific"),
    "india": ("india",),
}
COUNTRY_REGIONS: dict[str, set[str]] = {
    "nigeria": {"nigeria", "africa", "emea", "worldwide"},
    "kenya": {"kenya", "africa", "emea", "worldwide"},
    "ghana": {"ghana", "africa", "emea", "worldwide"},
    "south africa": {"south_africa", "africa", "emea", "worldwide"},
    "united kingdom": {"uk", "europe", "emea", "worldwide"},
    "germany": {"europe", "emea", "worldwide"},
    "france": {"europe", "emea", "worldwide"},
    "netherlands": {"europe", "emea", "worldwide"},
    "united states": {"us", "north_america", "americas", "worldwide"},
    "canada": {"canada", "north_america", "americas", "worldwide"},
    "brazil": {"latam", "americas", "worldwide"},
    "mexico": {"latam", "north_america", "americas", "worldwide"},
    "india": {"india", "apac", "worldwide"},
}
RESTRICTIVE = re.compile(r"\b(only|must (?:be )?(?:located|based|reside|live)|authori[sz]ed to work in|"
                         r"must have (?:the )?right to work|citizens? of|residents? of)\b", re.IGNORECASE)
TZ_CONSTRAINT = re.compile(r"(utc|gmt)\s?[+-−]\s?\d{1,2}|time ?zones?|overlap", re.IGNORECASE)

CURRENCY = {"$": "USD", "usd": "USD", "€": "EUR", "eur": "EUR", "£": "GBP", "gbp": "GBP", "₦": "NGN", "ngn": "NGN",
            "cad": "CAD", "aud": "AUD", "inr": "INR", "₹": "INR", "kes": "KES", "zar": "ZAR", "chf": "CHF"}
COMP = re.compile(
    r"(?P<cur1>[$€£₦₹]|usd|eur|gbp|ngn|cad|aud|inr|kes|zar|chf)?\s?(?P<min>\d[\d,.]*)\s?(?P<k1>k)?"
    r"(?:\s?(?:-|–|to)\s?(?P<cur2>[$€£₦₹]|usd|eur|gbp|ngn|cad|aud|inr|kes|zar|chf)?\s?(?P<max>\d[\d,.]*)\s?(?P<k2>k)?)?"
    r"\s?(?P<cur3>usd|eur|gbp|ngn|cad|aud|inr|kes|zar|chf)?"
    r"(?:\s?(?:/|per|a|an)\s?(?P<period>year|yr|annum|month|mo|week|wk|hour|hr|day))?",
    re.IGNORECASE)
PERIOD = {"year": "year", "yr": "year", "annum": "year", "month": "month", "mo": "month", "week": "week",
          "wk": "week", "hour": "hour", "hr": "hour", "day": "day"}
ANNUAL_FACTOR = {"year": 1, "month": 12, "week": 52, "day": 260, "hour": 2080}

REQ_HEAD = re.compile(r"^\s*(requirements?|what you(?:'ll)? need|must[- ]haves?|qualifications|you have|"
                      r"what we(?:'re)? looking for|required skills?|minimum qualifications)\s*:?\s*$", re.IGNORECASE)
PREF_HEAD = re.compile(r"^\s*(nice[- ]to[- ]haves?|bonus(?: points)?|preferred(?: qualifications| skills)?|"
                       r"pluses|it'?s a plus|extra credit|good to have)\s*:?\s*$", re.IGNORECASE)
OTHER_HEAD = re.compile(r"^\s*(about (?:us|the role)|responsibilities|what you'?ll do|benefits|perks|why join|"
                        r"how to apply)\s*:?\s*$", re.IGNORECASE)
SENIORITY = [("intern", re.compile(r"\bintern(ship)?\b", re.I)), ("junior", re.compile(r"\b(junior|jr\.?|entry)\b", re.I)),
             ("senior", re.compile(r"\b(senior|sr\.?)\b", re.I)), ("lead", re.compile(r"\b(lead|principal|staff)\b", re.I)),
             ("mid", re.compile(r"\b(mid|intermediate)\b", re.I))]
EMPLOYMENT = [("internship", re.compile(r"\bintern(ship)?\b", re.I)), ("contract", re.compile(r"\b(contract|freelance|contractor)\b", re.I)),
              ("part_time", re.compile(r"\bpart[- ]time\b", re.I)), ("full_time", re.compile(r"\bfull[- ]time\b", re.I))]
RELATIVE = re.compile(r"(\d+)\s+(minute|hour|day|week|month)s?\s+ago", re.IGNORECASE)


@dataclass
class Compensation:
    min: float | None = None
    max: float | None = None
    currency: str | None = None
    period: str | None = None
    text: str | None = None

    def annual(self) -> tuple[float | None, float | None]:
        f = ANNUAL_FACTOR.get(self.period or "year", 1)
        return (self.min * f if self.min else None, self.max * f if self.max else None)


@dataclass
class Eligibility:
    status: str  # explicit_worldwide | explicit_regions | restricted | unclear
    regions: list[str] = field(default_factory=list)
    text: str | None = None
    timezone_constraint: str | None = None


@dataclass
class FinalJob:
    raw: NormalizedJob
    canonical_url: str
    apply_url: str | None
    application_domain: str | None
    employer_domain: str | None
    remote_status: str
    eligibility: Eligibility
    compensation: Compensation
    employment_type: str | None
    seniority: str | None
    posted_at: datetime | None
    deadline_at: datetime | None
    requirements_required: list[str]
    requirements_preferred: list[str]
    skills_required: list[str]
    skills_preferred: list[str]
    description_text: str
    content_hash: str
    fingerprint: str
    title_key: str
    injection_suspected: bool


def canonical_url(url: str) -> str:
    p = urlparse(url.strip())
    query = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=False) if not TRACKING_PARAMS.match(k)]
    path = re.sub(r"/+$", "", p.path) or "/"
    return urlunparse((p.scheme.lower() or "https", (p.hostname or "").lower().removeprefix("www."), path, "",
                       urlencode(sorted(query)), ""))


def domain_of(url: str | None) -> str | None:
    if not url:
        return None
    host = (urlparse(url).hostname or "").lower().removeprefix("www.")
    return host or None


def parse_relative_date(text: str, reference: datetime) -> datetime | None:
    m = RELATIVE.search(text or "")
    if not m:
        return None
    n, unit = int(m.group(1)), m.group(2).lower()
    delta = {"minute": timedelta(minutes=n), "hour": timedelta(hours=n), "day": timedelta(days=n),
             "week": timedelta(weeks=n), "month": timedelta(days=30 * n)}[unit]
    return reference - delta


def _num(raw: str | None, k: str | None) -> float | None:
    if not raw:
        return None
    cleaned = raw.replace(",", "")
    if cleaned.count(".") > 1:
        cleaned = cleaned.replace(".", "")
    try:
        val = float(cleaned)
    except ValueError:
        return None
    return val * 1000 if k else val


def parse_compensation(text: str | None) -> Compensation:
    if not text or not text.strip():
        return Compensation()
    best: Compensation | None = None
    for m in COMP.finditer(text):
        cur = m.group("cur1") or m.group("cur2") or m.group("cur3")
        if not cur:
            continue
        lo = _num(m.group("min"), m.group("k1") or m.group("k2"))
        hi = _num(m.group("max"), m.group("k2"))
        if lo is None or lo < 1:
            continue
        period = PERIOD.get((m.group("period") or "").lower())
        if period is None:
            period = "year" if (hi or lo) >= 10000 else ("hour" if (hi or lo) < 300 else "month")
        best = Compensation(min=lo, max=hi or lo, currency=CURRENCY.get(cur.lower(), cur.upper()), period=period,
                            text=normalize_ws(text)[:255])
        break
    return best or Compensation(text=normalize_ws(text)[:255])


def parse_eligibility(*texts: str | None) -> Eligibility:
    exact = next((t for t in texts if t and t.strip()), None)
    combined = " " + " ".join(t for t in texts if t) + " "
    # "anywhere in UTC+1 ±2h" / "anywhere within Europe" is a constraint, not worldwide eligibility.
    lowered = re.sub(r"\b(anywhere|work from anywhere)\s+(in|within|across)\b", " within ", combined.lower())
    regions = [r for r, aliases in REGION_ALIASES.items() if any(a in lowered for a in aliases)]
    tz = TZ_CONSTRAINT.search(combined)
    if not regions:
        return Eligibility("unclear", [], exact, tz.group(0) if tz else None)
    if "worldwide" in regions and not RESTRICTIVE.search(combined):
        return Eligibility("explicit_worldwide", regions, exact, tz.group(0) if tz else None)
    regions = [r for r in regions if r != "worldwide"]
    status = "restricted" if RESTRICTIVE.search(combined) else "explicit_regions"
    return Eligibility(status, regions, exact, tz.group(0) if tz else None)


def user_regions(country: str | None, extra: list[str]) -> set[str]:
    regions = set(COUNTRY_REGIONS.get((country or "").strip().lower(), set()))
    regions.update(r.lower() for r in extra or [])
    return regions


def extract_requirements(description: str) -> tuple[list[str], list[str]]:
    required: list[str] = []
    preferred: list[str] = []
    section: str | None = None
    for line in description.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if REQ_HEAD.match(stripped):
            section = "req"
            continue
        if PREF_HEAD.match(stripped):
            section = "pref"
            continue
        if OTHER_HEAD.match(stripped):
            section = None
            continue
        item = stripped.lstrip("-•*·→ ").strip()
        if section == "req" and len(item) > 2:
            required.append(item[:300])
        elif section == "pref" and len(item) > 2:
            preferred.append(item[:300])
        elif section is None:
            if re.search(r"\b(nice to have|bonus|preferred|a plus)\b", stripped, re.I):
                preferred.append(item[:300])
            elif re.search(r"\b(must have|required|you have|you will need|experience with)\b", stripped, re.I):
                required.append(item[:300])
    return required[:40], preferred[:40]


def _infer(patterns: list[tuple[str, re.Pattern[str]]], *texts: str | None) -> str | None:
    blob = " ".join(t for t in texts if t)
    for value, pat in patterns:
        if pat.search(blob):
            return value
    return None


def finalize(nj: NormalizedJob, retrieved_at: datetime | None = None) -> FinalJob:
    s = get_settings()
    retrieved_at = retrieved_at or datetime.now(UTC)
    # Defence in depth: every connector should already return plain text, but markup is stripped here too.
    desc = sanitize_untrusted(strip_html(nj.description_text) if "<" in nj.description_text
                              else nj.description_text, s.job_max_description_chars)
    title = sanitize_untrusted(strip_html(nj.title), 500)
    nj.title = title
    nj.employer_name = sanitize_untrusted(strip_html(nj.employer_name), 255) or "Unknown employer"
    eligibility = parse_eligibility(nj.eligibility_text or nj.location_text, desc[-1500:])
    remote_blob = f"{nj.remote_hint or ''} {nj.location_text or ''} {title} {desc[:3000]}".lower()
    if re.search(r"\bhybrid\b", remote_blob):
        remote = "hybrid"
    elif re.search(r"\b(remote|distributed|work from (home|anywhere))\b", remote_blob):
        remote = "remote"
    elif re.search(r"\b(on-?site|in office|office-based)\b", remote_blob):
        remote = "onsite"
    else:
        remote = "unknown"
    comp = parse_compensation(nj.compensation_text) if nj.compensation_text else Compensation()
    req, pref = extract_requirements(desc)
    skills_req = list(find_skills(" ".join(req)).keys()) if req else []
    skills_pref = [s for s in find_skills(" ".join(pref)).keys() if s not in skills_req] if pref else []
    if not req and not pref:
        skills_req = list(find_skills(title + " " + desc[:4000]).keys())
    posted = nj.posted_at or parse_relative_date(desc[:500], retrieved_at)
    canon = canonical_url(nj.source_url)
    apply_url = nj.apply_url or nj.source_url
    title_key = re.sub(r"[^a-z0-9 ]", "", title.lower())
    title_key = " ".join(sorted(set(title_key.split())))[:255]
    return FinalJob(
        raw=nj, canonical_url=canon, apply_url=apply_url, application_domain=domain_of(apply_url),
        employer_domain=nj.employer_domain or domain_of(nj.source_url), remote_status=remote,
        eligibility=eligibility, compensation=comp,
        employment_type=nj.employment_type and nj.employment_type.lower().replace("-", "_").replace(" ", "_")
        or _infer(EMPLOYMENT, title, desc[:2000]),
        seniority=nj.seniority or _infer(SENIORITY, title), posted_at=posted, deadline_at=nj.deadline_at,
        requirements_required=req, requirements_preferred=pref, skills_required=skills_req,
        skills_preferred=skills_pref, description_text=desc,
        content_hash=content_hash(nj.employer_name.lower(), title.lower(), desc[:5000]),
        fingerprint=fingerprint(desc[:5000]), title_key=title_key,
        injection_suspected=bool(detect_injection(title + " " + desc)))
