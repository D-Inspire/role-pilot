"""Source reliability, date handling, evidence strength and claim support (FR-031 … FR-034, FR-040).

An automated check can *find problems*; it is never proof that a claim is true (§10.3).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from app.core.text import keyword_set

HIGH_RELIABILITY = (
    "python.org", "docs.python.org", "github.com", "arxiv.org", "nist.gov", "owasp.org", "developer.mozilla.org",
    "react.dev", "nextjs.org", "vercel.com", "postgresql.org", "kubernetes.io", "w3.org", "ietf.org",
    "openai.com", "anthropic.com", "cloud.google.com", "aws.amazon.com", "learn.microsoft.com", "cisa.gov",
    "flutter.dev", "dart.dev", "nodejs.org", "typescriptlang.org", "fastapi.tiangolo.com", "djangoproject.com",
    "docker.com", "nvd.nist.gov", "cve.org",
)
MEDIUM_RELIABILITY = (
    "arstechnica.com", "theverge.com", "techcrunch.com", "infoq.com", "thenewstack.io", "wired.com",
    "zdnet.com", "theregister.com", "news.ycombinator.com", "bleepingcomputer.com", "lwn.net",
    "stackoverflow.blog", "martinfowler.com", "acm.org", "ieee.org", "nature.com",
)
LOW_RELIABILITY = ("medium.com", "dev.to", "substack.com", "hashnode.dev", "blogspot.com", "wordpress.com")

CONFLICT_MARKERS = re.compile(
    r"\b(disputed|denied|debunked|false claim|retracted|correction:|contradicts|unconfirmed|rumou?r|alleged)\b",
    re.IGNORECASE,
)
_MONTHS = "january|february|march|april|may|june|july|august|september|october|november|december"
EVENT_DATE = re.compile(rf"\b(?:on|since|from)\s+(({_MONTHS})\s+\d{{1,2}},\s+\d{{4}}|\d{{4}}-\d{{2}}-\d{{2}})",
                        re.IGNORECASE)
RELIABILITY_POINTS = {"high": 40, "medium": 25, "low": 10, "unknown": 8}


def reliability_for_domain(domain: str) -> str:
    d = domain.lower()

    def match(suffixes: tuple[str, ...]) -> bool:
        return any(d == s or d.endswith("." + s) for s in suffixes)

    if match(HIGH_RELIABILITY) or d.endswith(".gov") or d.endswith(".edu") or d.startswith("docs."):
        return "high"
    if match(MEDIUM_RELIABILITY):
        return "medium"
    if match(LOW_RELIABILITY):
        return "low"
    return "unknown"


def extract_event_date(text: str) -> datetime | None:
    """Date the event happened, if the text states one — distinct from publication date (FR-032)."""
    m = EVENT_DATE.search(text or "")
    if not m:
        return None
    raw = m.group(1)
    for fmt in ("%B %d, %Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw.title() if fmt.startswith("%B") else raw, fmt).replace(tzinfo=UTC)
        except ValueError:
            continue
    return None


@dataclass
class SourceView:
    url: str
    domain: str
    title: str
    excerpt: str
    reliability: str
    published_at: datetime | None
    event_date: datetime | None = None
    injection_suspected: bool = False


@dataclass
class EvidenceAssessment:
    strength: float  # 0..100
    distinct_domains: int
    usable_sources: int
    conflicts: list[str] = field(default_factory=list)
    uncertainty: list[str] = field(default_factory=list)
    newest_published_at: datetime | None = None
    is_breaking: bool = False


def assess(sources: list[SourceView], now: datetime | None = None) -> EvidenceAssessment:
    now = now or datetime.now(UTC)
    usable = [s for s in sources if not s.injection_suspected]
    uncertainty: list[str] = []
    if len(usable) < len(sources):
        uncertainty.append(f"{len(sources) - len(usable)} source(s) ignored: suspicious embedded instructions")
    by_domain: dict[str, str] = {}
    for s in usable:
        prev = by_domain.get(s.domain)
        if prev is None or RELIABILITY_POINTS[s.reliability] > RELIABILITY_POINTS[prev]:
            by_domain[s.domain] = s.reliability
    strength = min(100.0, sum(RELIABILITY_POINTS[r] for r in by_domain.values()))
    conflicts = [f"'{s.title[:80]}' contains contradiction language" for s in usable
                 if CONFLICT_MARKERS.search(s.title + " " + s.excerpt)]
    event_dates = [s.event_date for s in usable if s.event_date]
    if len(event_dates) >= 2 and max(event_dates) - min(event_dates) > timedelta(days=30):
        conflicts.append("Sources disagree on when the event happened")
    if len(by_domain) == 1:
        uncertainty.append("Only one independent source")
    if all(r in ("low", "unknown") for r in by_domain.values()) and by_domain:
        uncertainty.append("No high- or medium-reliability source")
    dated = [s.published_at for s in usable if s.published_at]
    newest = max(dated) if dated else None
    if not dated and usable:
        uncertainty.append("No publication dates available — timeliness unknown")
    # FR-034: "breaking" requires dated evidence ≤48h old from ≥2 independent domains.
    recent_domains = {s.domain for s in usable if s.published_at and now - s.published_at <= timedelta(hours=48)}
    is_breaking = len(recent_domains) >= 2
    if conflicts:
        strength = max(0.0, strength - 20 * len(conflicts))
    return EvidenceAssessment(strength=round(strength, 1), distinct_domains=len(by_domain), usable_sources=len(usable),
                              conflicts=conflicts, uncertainty=uncertainty, newest_published_at=newest,
                              is_breaking=is_breaking)


NUMBER = re.compile(r"\b\d+(?:[.,]\d+)?%?|\$\d+(?:[.,]\d+)?[kmb]?\b", re.IGNORECASE)


def claim_supported(sentence: str, source_texts: list[str]) -> tuple[bool, str]:
    """Rough support check: numbers must appear in a source and ≥40% of keywords overlap."""
    nums = {n.strip(".,") for n in NUMBER.findall(sentence) if not re.fullmatch(r"(19|20)\d\d", n)}
    kws = keyword_set(sentence)
    best = 0.0
    for text in source_texts:
        skw = keyword_set(text)
        overlap = len(kws & skw) / max(1, len(kws))
        nums_ok = all(n in text for n in nums)
        if nums_ok:
            best = max(best, overlap)
    if nums and best == 0.0:
        return False, "figures not found in any cited source"
    if best >= 0.4:
        return True, "supported by cited source"
    return False, "weak overlap with cited sources"
