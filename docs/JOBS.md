# Remote Jobs

## Sources and capability matrix

| Source | Search | Detail | Alerts | Submit | Notes |
|---|---|---|---|---|---|
| Remotive (public API) | ✓ | — | — | — | Attribution and link-back required; low request rate (min 6 h between runs) |
| Greenhouse Job Board API | ✓ | ✓ | — | — | Read-only, per employer board token (`GREENHOUSE_BOARDS`) |
| Lever Postings API | ✓ | ✓ | — | — | Read-only, per company (`LEVER_COMPANIES`) |
| RSS/Atom feeds | ✓ | — | ✓ | — | Only feeds the publisher offers for syndication (`JOB_RSS_FEEDS`) |
| Manual URL / pasted text | — | ✓ | — | — | SSRF-safe fetch; listing stays "unverified" |
| Sample listings (fixture) | ✓ | ✓ | — | — | Development and tests only; clearly labeled |
| LinkedIn Jobs, X job posts | — | — | — | — | No authorized third-party access confirmed; disabled and never simulated |

Every source starts **disabled** with terms review `pending`. An admin records a review (`POST /jobs/sources/{id}/terms-review`), then enables the source. The database rejects `enabled=true` without an approved review. Sources can be paused individually.

## Preferences and hard filters

Preferences cover include/exclude terms, role families, seniority, work types, eligible regions, your country, salary floor and currency, blocked employers, run times and timezone.

Hard filters always beat scores: an expired or closed listing, suspected fraud, a prohibited location, a blocked employer, an excluded term, or a disallowed work type each suppress the match. Feedback never changes these silently; for example, "scam" feedback only *suggests* blocking the employer.

Matching skills come from approved demonstrated and stated profile claims, your default CV, and skills you add. Emerging interests are shown but never count as a match.

## Schedule (§B.4)

- Runs twice daily by default (08:00 and 18:00) in your IANA timezone and is stored in UTC.
- **DST:** a non-existent local time (spring-forward gap) runs at the shifted wall time; an ambiguous time (fall-back) runs once, at its first occurrence.
- **Idempotent:** one run per user, source and slot, enforced by a unique constraint.
- **Missed-run recovery:** only the most recent missed slot within 12 hours runs.
- **Resilient:** jittered start (≤10 min), bounded retries with exponential backoff, and a per-source checkpoint cursor. A failing source is isolated and doesn't affect the others, and its failure notification is sent once per day.
- **Controls:** "Run now" (5-minute cooldown), pause discovery, pause a source.

## Normalization and dedup

- **Canonical URLs:** tracking parameters stripped, lowercased host.
- **Parsed fields:** absolute and relative dates, compensation (currency, range, period), employment type and seniority.
- **Remote status:** remote, hybrid, onsite or unknown.
- **Eligibility:** the employer's **exact wording** is kept. Status is `explicit_worldwide`, `explicit_regions`, `restricted` or `unclear`; "anywhere in UTC+1" is a constraint, not worldwide.
- **Requirements:** required vs. preferred, by section.
- **Duplicates:** detected by source + external id, canonical URL, content hash, or same employer with a similar title and description. A duplicate adds a provenance row instead of a new listing.

## Verification (JOB-021)

- **Freshness:** stale after 45 days; expired once the deadline passes.
- **Domains:** the application domain is compared with the employer domain. Known applicant-tracking hosts are accepted; lookalike domains and URL shorteners are flagged.
- **Scam signals:** upfront fees, crypto or gift cards, bank or identity requests, off-platform messaging, no interview, implausible pay, pressure tactics, free-email recruiters. Each signal is weighted and shown with its evidence excerpt. A high score blocks the listing as `blocked_suspected_fraud`, and the wording is always "possible indicators", never an accusation.
- **Embedded instructions:** flagged and ignored.

## Scoring (§B.5)

The score combines skills 30%, role 20%, eligibility 15%, seniority 10%, compensation 10%, freshness 10% and credibility 5%. Weights are configurable, and the score version is `job-score-v1`. Unknown inputs score 20/100 and are labeled "unknown", never favorable. Every match has a breakdown, notes and an explanation, including exact vs. adjacent skills and missing required ones. The score is a fit-ranking sort aid, **not a hiring probability**. Ordering is stable: score, then posted date, then reference number.

## Commands (§B.7.2)

`POST /commands` interprets text into a typed proposal with its policy result; `POST /commands/{id}/execute` runs it after re-evaluating policy. Examples: find, show the top N eligible for a country, exclude, prepare, revise, request submit, confirm, stop applications, pause discovery. Generic commands like "apply to the best jobs" and missing job references trigger a clarification question. Confirm commands never submit; they point to the bound confirmation screen.
