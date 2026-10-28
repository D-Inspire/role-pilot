"""Explainable job-fit ranking (§B.5, JOB-008/009).

Weights 30/20/15/10/10/10/5, configurable and versioned. The score is a *sorting aid, not a
hiring probability*. Missing data is reported as "unknown" and scored conservatively (never as a
favourable match). Hard exclusions suppress a result regardless of score.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from app.core.errors import ValidationFailed
from app.core.taxonomy import ROLE_FAMILIES, families_for_skills, is_adjacent, role_families_for_title
from app.jobs.normalization import user_regions
from app.models.jobs import JobListing, JobSearchPreferences

SCORE_VERSION = "job-score-v1"
DEFAULT_WEIGHTS = {"skills": 0.30, "role": 0.20, "eligibility": 0.15, "seniority": 0.10, "compensation": 0.10,
                   "freshness": 0.10, "credibility": 0.05}
UNKNOWN_VALUE = 20.0  # unknown is scored low and labelled — never assumed favourable
SENIORITY_ORDER = ["intern", "junior", "mid", "senior", "lead"]


def validate_weights(w: dict[str, Any] | None) -> dict[str, float]:
    if not w:
        return dict(DEFAULT_WEIGHTS)
    if set(w) - set(DEFAULT_WEIGHTS):
        raise ValidationFailed(f"Unknown weight keys: {sorted(set(w) - set(DEFAULT_WEIGHTS))}")
    merged = {**DEFAULT_WEIGHTS, **{k: float(v) for k, v in w.items()}}
    if any(v < 0 for v in merged.values()) or abs(sum(merged.values()) - 1) > 0.01:
        raise ValidationFailed("Weights must be non-negative and sum to 1.0")
    return merged


@dataclass
class MatchResult:
    score: float
    breakdown: dict[str, Any]
    matched_skills: list[str] = field(default_factory=list)
    adjacent_skills: list[str] = field(default_factory=list)
    missing_skills: list[str] = field(default_factory=list)
    eligibility_evidence: dict[str, Any] = field(default_factory=dict)
    explanation: str = ""
    hard_excluded: bool = False
    exclusion_reasons: list[str] = field(default_factory=list)


def _skills_component(listing: JobListing, skills: set[str]) -> tuple[float | None, list[str], list[str], list[str], str]:
    req = list(listing.skills_required or [])
    pref = list(listing.skills_preferred or [])
    basis = req or pref
    if not basis:
        return None, [], [], [], "No identifiable skill requirements (unknown)"
    exact = [s for s in basis if s in skills]
    adjacent = [s for s in basis if s not in skills and any(is_adjacent(s, u) for u in skills)]
    missing = [s for s in req if s not in skills]
    value = 100 * (len(exact) + 0.4 * len(adjacent)) / len(basis)
    pref_hit = [s for s in pref if s in skills] if req else []
    if pref_hit:
        value = min(100, value + 5 * len(pref_hit))
    note = f"{len(exact)}/{len(basis)} {'required' if req else 'listed'} skills evidenced"
    return value, exact + pref_hit, adjacent, missing, note


def score_listing(listing: JobListing, prefs: JobSearchPreferences, skills: set[str],
                  now: datetime | None = None) -> MatchResult:
    now = now or datetime.now(UTC)
    weights = validate_weights(prefs.score_weights)
    comps: dict[str, float | None] = {}
    notes: dict[str, str] = {}
    reasons: list[str] = []

    sv, matched, adjacent, missing, notes["skills"] = _skills_component(listing, skills)
    comps["skills"] = sv

    title_fams = set(role_families_for_title(listing.title))
    wanted = set(prefs.role_families or []) or families_for_skills(list(skills))
    learned = (prefs.learned_adjustments or {}).get("role_family", {})
    if title_fams & wanted:
        comps["role"] = 100.0
        notes["role"] = f"Title matches target role families: {', '.join(sorted(title_fams & wanted))}"
    elif "software" in title_fams:
        comps["role"] = 60.0
        notes["role"] = "General software role; adjacent to your target families"
    elif title_fams:
        comps["role"] = 25.0
        notes["role"] = f"Role family ({', '.join(sorted(title_fams))}) differs from your targets"
    else:
        comps["role"] = None
        notes["role"] = "Role family unclear (unknown)"
    if comps["role"] is not None:
        bump = sum(float(learned.get(f, 0)) for f in title_fams)
        comps["role"] = max(0.0, min(100.0, comps["role"] + max(-10.0, min(10.0, bump))))
    if prefs.include_terms and any(t.lower() in listing.title.lower() for t in prefs.include_terms):
        comps["role"] = min(100.0, (comps["role"] or UNKNOWN_VALUE) + 10)

    regions = user_regions(prefs.user_country, prefs.eligible_regions or [])
    elig_status = listing.eligibility_status
    listing_regions = set(listing.eligible_regions or [])
    evidence = {"status": elig_status, "employer_wording": listing.eligibility_text,
                "listing_regions": sorted(listing_regions), "your_regions": sorted(regions)}
    if elig_status == "explicit_worldwide":
        comps["eligibility"] = 100.0
        notes["eligibility"] = f"Employer states: \"{listing.eligibility_text}\""
    elif elig_status in ("explicit_regions", "restricted") and regions:
        if listing_regions & regions:
            comps["eligibility"] = 95.0
            notes["eligibility"] = f"\"{listing.eligibility_text}\" includes {', '.join(sorted(listing_regions & regions))}"
        else:
            comps["eligibility"] = 0.0
            reasons.append("location_ineligible")
            notes["eligibility"] = f"\"{listing.eligibility_text}\" does not include your location"
    else:
        comps["eligibility"] = None
        notes["eligibility"] = "Eligibility unclear or your location is not set (unknown) — verify before applying"
    if listing.remote_status == "onsite":
        reasons.append("not_remote")

    if listing.seniority and prefs.seniority:
        if listing.seniority in prefs.seniority:
            comps["seniority"] = 100.0
        else:
            try:
                gap = min(abs(SENIORITY_ORDER.index(listing.seniority) - SENIORITY_ORDER.index(s))
                          for s in prefs.seniority if s in SENIORITY_ORDER)
            except ValueError:
                gap = 2
            comps["seniority"] = max(0.0, 100 - 40 * gap)
        notes["seniority"] = f"Listing level: {listing.seniority}"
    else:
        comps["seniority"] = None
        notes["seniority"] = "Seniority not stated or no preference set (unknown)"

    if listing.compensation_min or listing.compensation_max:
        top = listing.compensation_max or listing.compensation_min or 0
        factor = {"year": 1, "month": 12, "week": 52, "day": 260, "hour": 2080}.get(listing.compensation_period or "year", 1)
        annual = top * factor
        if prefs.salary_floor and prefs.salary_currency:
            pf = {"year": 1, "month": 12, "week": 52, "hour": 2080}.get(prefs.salary_period or "year", 1)
            floor = prefs.salary_floor * pf
            if listing.compensation_currency == prefs.salary_currency:
                comps["compensation"] = 100.0 if annual >= floor else max(0.0, 80 * annual / floor)
                notes["compensation"] = f"{listing.compensation_text} vs your floor {prefs.salary_floor:,.0f} {prefs.salary_currency}/{prefs.salary_period}"
            else:
                comps["compensation"] = 60.0
                notes["compensation"] = f"{listing.compensation_text} (different currency — not compared)"
        else:
            comps["compensation"] = 80.0
            notes["compensation"] = f"Compensation stated: {listing.compensation_text}"
    else:
        comps["compensation"] = None
        notes["compensation"] = "Compensation not stated (unknown)"

    if listing.posted_at:
        days = (now - listing.posted_at).days
        fresh = 100.0 if days <= 3 else 85.0 if days <= 7 else 70.0 if days <= 14 else \
            50.0 if days <= 30 else 30.0 if days <= 45 else 10.0
        if listing.deadline_at and 0 <= (listing.deadline_at - now).days <= 3:
            fresh = max(0.0, fresh - 20)
        comps["freshness"] = fresh
        notes["freshness"] = f"Posted {days} day(s) ago"
    else:
        comps["freshness"] = None
        notes["freshness"] = "Posting date unknown"

    cred = {"domain_verified": 90.0, "unverified": 50.0}.get(listing.verification_status, 50.0)
    if listing.risk_level == "medium":
        cred = 30.0
    comps["credibility"] = cred
    notes["credibility"] = f"Verification: {listing.verification_status}; risk: {listing.risk_level}"

    # Hard exclusions — never overridden by a high score (JOB-008).
    if listing.listing_status in ("expired", "closed"):
        reasons.append(f"listing_{listing.listing_status}")
    if listing.listing_status == "blocked_suspected_fraud" or listing.risk_level == "high":
        reasons.append("suspected_fraud")
    blocked = {b.lower().strip() for b in prefs.blocked_employers or []}
    if listing.employer_name.lower().strip() in blocked or (listing.employer_domain or "") in blocked:
        reasons.append("blocked_employer")
    blob = f"{listing.title} {listing.description_text}".lower()
    hit_terms = [t for t in prefs.exclude_terms or [] if t and t.lower() in blob]
    if hit_terms:
        reasons.append("excluded_terms:" + ",".join(hit_terms[:5]))
    if prefs.work_types and listing.employment_type and listing.employment_type not in prefs.work_types:
        reasons.append(f"work_type_{listing.employment_type}")

    unknown = [k for k, v in comps.items() if v is None]
    values = {k: (UNKNOWN_VALUE if v is None else round(v, 1)) for k, v in comps.items()}
    score = round(sum(weights[k] * values[k] for k in DEFAULT_WEIGHTS), 1)
    breakdown = {"components": values, "unknown": unknown, "weights": weights, "notes": notes,
                 "weighted": {k: round(weights[k] * values[k], 2) for k in DEFAULT_WEIGHTS}, "version": SCORE_VERSION,
                 "disclaimer": "Fit ranking to help you sort — not a hiring probability."}
    parts = [notes["skills"]]
    if matched:
        parts.append(f"evidenced: {', '.join(matched[:6])}")
    if adjacent:
        parts.append(f"adjacent (related, not proven): {', '.join(adjacent[:4])}")
    if missing:
        parts.append(f"missing required: {', '.join(missing[:6])}")
    parts.append(notes["eligibility"])
    if unknown:
        parts.append(f"unknown: {', '.join(unknown)}")
    return MatchResult(score=0.0 if reasons else score, breakdown={**breakdown, "raw_score": score},
                       matched_skills=matched, adjacent_skills=adjacent, missing_skills=missing,
                       eligibility_evidence=evidence, explanation="; ".join(parts) + ".", hard_excluded=bool(reasons),
                       exclusion_reasons=reasons)


ROLE_FAMILY_NAMES = sorted(ROLE_FAMILIES)
