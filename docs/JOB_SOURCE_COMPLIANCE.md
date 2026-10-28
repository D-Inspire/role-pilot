# Job Source Compliance

Each source has its terms reviewed **before** it's enabled. The review is recorded in the app (`terms_review_status`, notes, date) and summarized here. Status as of 2026-10-27: **no live source has been reviewed in this deployment**. The rows below list what the reviewer must confirm.

| Source | Terms / docs | Authorization | Quotas & etiquette | Regions | Submission | Last review |
|---|---|---|---|---|---|---|
| Remotive API | remotive.com/remote-jobs/api-documentation | None (public) | Few requests per day; attribution and link back to Remotive required; no reselling | Worldwide listings, employer-specific limits | Not offered | Pending |
| Greenhouse Job Board API | developers.greenhouse.io/job-board.html | None for GET (public boards) | Respectful rates (1/h per board configured) | Per employer | The application POST needs the *employer's* key → not usable by a third party | Pending |
| Lever Postings API | github.com/lever/postings-api | None for GET | Respectful rates | Per employer | The apply endpoint is intended for the employer's own site → not used | Pending |
| RSS feeds | Each publisher's terms | None | Obey robots.txt and the publisher's syndication terms | Varies | n/a | Pending per feed |
| LinkedIn Jobs | linkedin.com/legal/l/api-terms-of-use | Partner-only | No scraping | — | Not available | Not approvable (no authorized access) |
| X job posts | developer.x.com terms | Paid tiers; job search not offered | No scraping | — | Not available | Not approvable |

## Rules applied in code

- Only official or public APIs and publisher-provided feeds are used. No authenticated or private areas, no anti-bot or CAPTCHA bypass, no identity rotation, no rate-limit evasion (§B.3.5, §B.4).
- Per-source `min_interval_seconds` is respected across runs. Failures back off exponentially with at most 3 attempts.
- `User-Agent` identifies RolePilot.
- Manual URL fetches are SSRF-protected and limited to public pages.
- Re-review before production and whenever a provider changes its terms (see `docs/SOURCE_VALIDATION.md`).
