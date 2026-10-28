"""Listing verification: freshness/expiry, official-domain checks, eligibility evidence and
fraud-risk signals (JOB-010, JOB-021, §B.10). Signals are *indicators*, never accusations."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from app.core.text import levenshtein
from app.jobs.normalization import FinalJob

ATS_DOMAINS = ("greenhouse.io", "lever.co", "workable.com", "ashbyhq.com", "smartrecruiters.com",
               "myworkdayjobs.com", "bamboohr.com", "recruitee.com", "breezy.hr", "jobvite.com", "icims.com",
               "teamtailor.com", "personio.de", "personio.com", "remotive.com", "weworkremotely.com", "jobs.lever.co")
SHORTENERS = ("bit.ly", "tinyurl.com", "t.co", "goo.gl", "ow.ly", "is.gd", "cutt.ly", "rebrand.ly")
FREE_EMAIL = re.compile(r"[\w.+-]+@(gmail|yahoo|outlook|hotmail|proton|icloud|aol)\.\w+", re.IGNORECASE)
STALE_DAYS = 45

SIGNALS: list[tuple[str, int, re.Pattern[str], str]] = [
    ("upfront_payment", 3, re.compile(r"\b(registration|processing|application|training|onboarding|starter)\s+fee\b|"
                                      r"\bpay (?:a|the|for)\b.{0,40}\b(fee|training|equipment|kit|laptop)\b", re.I),
     "Asks the candidate to pay a fee or buy equipment/training"),
    ("crypto_or_gift_cards", 3, re.compile(r"\b(usdt|bitcoin|btc|crypto(?:currency)? (?:payment|transfer)|gift cards?|"
                                           r"western union|moneygram)\b", re.I),
     "Mentions crypto transfers, gift cards or money-transfer services"),
    ("bank_or_identity_request", 2, re.compile(r"\b(bank (?:account )?details|account number|send (?:a )?(?:copy of )?"
                                               r"(?:your )?(?:passport|id card|ssn|national id|bvn)|social security)\b",
                                               re.I),
     "Requests bank details or identity documents before any interview"),
    ("off_platform_contact", 2, re.compile(r"\b(telegram|whatsapp|signal app|wechat|text (?:us|me) at)\b", re.I),
     "Moves communication to messaging apps"),
    ("no_interview", 1, re.compile(r"\b(no interview|without (?:an )?interview|hired (?:immediately|instantly)|"
                                   r"start today|guaranteed (?:job|income|hire))\b", re.I),
     "Promises hiring without an interview or guaranteed income"),
    ("implausible_pay", 2, re.compile(r"\b(earn|make)\s+\$?\d[\d,]*\s*(?:per|a|/)?\s*(?:day|week)\b", re.I),
     "Advertises unusually high short-term earnings"),
    ("urgency_pressure", 1, re.compile(r"\b(act now|limited slots|only \d+ (?:spots|positions) left|apply within "
                                       r"\d+ hours)\b", re.I), "Uses pressure tactics"),
]


@dataclass
class Verification:
    listing_status: str
    verification_status: str
    risk_level: str
    risk_flags: list[dict[str, Any]] = field(default_factory=list)


def _root(domain: str | None) -> str:
    if not domain:
        return ""
    parts = domain.split(".")
    return parts[-2] if len(parts) >= 2 else parts[0]


def verify(fj: FinalJob, now: datetime | None = None, cross_source_count: int = 1) -> Verification:
    now = now or datetime.now(UTC)
    flags: list[dict[str, Any]] = []
    status = "open"
    if fj.deadline_at and fj.deadline_at < now:
        status = "expired"
        flags.append({"code": "deadline_passed", "severity": "info", "detail": "The application deadline has passed",
                      "evidence": fj.deadline_at.isoformat()})
    if fj.posted_at and now - fj.posted_at > timedelta(days=STALE_DAYS):
        flags.append({"code": "stale_listing", "severity": "warning",
                      "detail": f"Posted more than {STALE_DAYS} days ago — may be filled",
                      "evidence": fj.posted_at.date().isoformat()})
    if fj.posted_at is None:
        flags.append({"code": "unknown_post_date", "severity": "info", "detail": "Posting date not provided"})
    blob = f"{fj.raw.title}\n{fj.description_text}\n{fj.raw.compensation_text or ''}"
    score = 0
    for code, weight, pattern, detail in SIGNALS:
        m = pattern.search(blob)
        if m:
            score += weight
            start = max(0, m.start() - 60)
            flags.append({"code": code, "severity": "high" if weight >= 3 else "warning", "detail": detail,
                          "evidence": blob[start:m.end() + 60].strip()})
    if FREE_EMAIL.search(blob):
        score += 1
        flags.append({"code": "free_email_contact", "severity": "warning",
                      "detail": "Recruiter contact uses a free email provider", "evidence": FREE_EMAIL.search(blob).group(0)})  # type: ignore[union-attr]
    ann_min, ann_max = fj.compensation.annual()
    if fj.compensation.currency == "USD" and ann_max and (ann_max > 600_000 or (fj.seniority in ("junior", "intern")
                                                                                and ann_max > 250_000)):
        score += 2
        flags.append({"code": "implausible_compensation", "severity": "warning",
                      "detail": "Compensation is far above typical ranges for this level",
                      "evidence": fj.compensation.text or ""})
    app_dom, emp_dom = fj.application_domain, fj.employer_domain
    domain_verified = False
    if app_dom:
        if any(app_dom == d or app_dom.endswith("." + d) for d in SHORTENERS):
            score += 2
            flags.append({"code": "url_shortener", "severity": "warning", "detail": "Application link uses a URL shortener",
                          "evidence": app_dom})
        elif emp_dom and (app_dom == emp_dom or app_dom.endswith("." + emp_dom) or emp_dom.endswith("." + app_dom)):
            domain_verified = True
        elif any(app_dom == d or app_dom.endswith("." + d) for d in ATS_DOMAINS):
            domain_verified = True
            flags.append({"code": "ats_domain", "severity": "info",
                          "detail": "Application hosted on a known applicant-tracking system", "evidence": app_dom})
        elif emp_dom:
            dist = levenshtein(_root(app_dom), _root(emp_dom))
            if _root(emp_dom) in _root(app_dom) or 0 < dist <= 2:
                score += 3
                flags.append({"code": "lookalike_domain", "severity": "high",
                              "detail": "Application domain resembles but does not match the employer's domain",
                              "evidence": f"{app_dom} vs {emp_dom}"})
            else:
                score += 1
                flags.append({"code": "domain_mismatch", "severity": "warning",
                              "detail": "Application domain differs from the listing's domain",
                              "evidence": f"{app_dom} vs {emp_dom}"})
    if fj.injection_suspected:
        flags.append({"code": "contains_instructions", "severity": "warning",
                      "detail": "Listing text contains instructions aimed at automated tools; they are ignored"})
    if fj.eligibility.status == "unclear":
        flags.append({"code": "eligibility_unclear", "severity": "warning",
                      "detail": "Location eligibility is not stated explicitly"})
    risk = "high" if score >= 4 else ("medium" if score >= 2 else "low")
    if risk == "high":
        status = "blocked_suspected_fraud" if status == "open" else status
    if fj.raw.metadata.get("manual"):
        verification = "unverified"
    elif domain_verified and cross_source_count >= 1 and risk == "low":
        verification = "domain_verified"
    else:
        verification = "unverified"
    return Verification(listing_status=status, verification_status=verification, risk_level=risk, risk_flags=flags)
