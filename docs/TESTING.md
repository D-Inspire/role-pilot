# Testing

| Suite | Command | Count | Covers |
|---|---|---|---|
| Backend | `cd backend && .venv/Scripts/python -m pytest` | 178 | below |
| Web components | `cd web && npm test` | 12 | status/risk mapping, accessible fields, confirm dialog focus/escape, full-package confirmation binding, stale rejection display |
| Web E2E + a11y | `cd web && npx playwright test` (live stack) | 22 per viewport (44 total) | sign-in validation, redirect, emergency pause round trip against the real API, axe WCAG 2.1 AA on every screen, skip link, command box never submits, analyze→pillars→draft→review, phone width without horizontal scroll |
| Mobile unit/widget | `cd mobile && flutter test` | 17 | status parity, push routing, deep links, error mapping, generated models, login validation, pause (two taps, biometric gated, server state), denied biometric sends nothing, full-package confirm disabled until reviewed, stale confirmation reason shown, goldens light/dark |
| Mobile flow | `flutter test integration_test/app_flow_test.dart -d <device>` | 1 | login → approve draft → pause → review application → stale confirm blocked → deep link |
| Contracts | `node packages/design-tokens/scripts/build.mjs --check`, `python backend/scripts/export_openapi.py --check`, `npm run api:check`, `python packages/openapi/generate_dart.py --check` | — | 60 contrast pairs, token / OpenAPI / TS / Dart drift |

## Backend test map

| File | PRD sections |
|---|---|
| `test_foundation_auth.py` | Steps 0–1, FR-001…006, SEC-004/005: redaction, JSON logs, production config guard, login rate limit, refresh rotation + reuse revocation, web cookie-only refresh, settings validation, auto-publish off by default |
| `test_ingestion.py` | Step 2, FR-007…017, SEC-006…008: both parsers, ≥98% extraction on the fixture corpus, dedup/incremental, credentials never indexed, redaction, category exclusion, injection inert, exclusion removes chunks and evidence, deletion with derived data, malicious archives (traversal, zip bomb, bad JSON), cross-user isolation |
| `test_knowledge_research_content.py` | Steps 3–5, §9, §10, §16.3: skill vs. stated experience vs. interest vs. hypothesis, opinion patterns, evidence coverage, no assistant text or secrets as evidence, 3–5 pillars, claim correction/versioning, scoring formula, breaking-news guard, injection sources ignored, event vs. publication date, originality, exclusions/duplicates, alternatives, platform variants, X limits, revisions, fabricated personal claim detection, misleading certainty/privacy, **ten-drafts milestone** |
| `test_policy_publishing.py` | Steps 6, 8, 9, §11, §12: state machine, no schedule without approval, risk acknowledgement, stale revision, material edit invalidation, blocked drafts, idempotent approve, encrypted tokens, OAuth state replay, FB Pages/X, disconnect, publish result, **timeout without duplicate**, reconcile-before-retry, backoff, rate limit, **revoked permissions**, **pause enforced in worker**, content tampering, cancel/reschedule, stale leases, threads, manual copy, onboarding lock, ineligible never auto-queued, each §11.2 rule, policy-change invalidation, audit |
| `test_jobs.py` | Steps 11–13, §B.4/B.5: preferences validation, profile skills, terms-gated sources (incl. DB constraint), admin-only review, canonical URLs, compensation parsing, exact eligibility wording, relative dates, dedup, US-only exclusion, scam blocking with evidence, expired exclusion, unknown ≠ favorable, explanations, injected job descriptions inert, idempotent runs / no duplicate notifications, exclusion re-scoring, blocked employers, feedback never changes hard filters, **source outage isolation**, SSRF (private IPs, metadata, credentials, ports, redirects), connector contracts (quota, malformed), timezone slots, **DST**, **missed-run recovery**, **idempotent dispatch**, discovery pause, saved searches/metrics/insights disclosure, isolation |
| `test_applications_commands.py` | Steps 14–16, §B.6, §B.11: all eight spec commands, ambiguity → clarification, model `allowed=true` ignored, command flow never submits, evidence-grounded package, nothing invented without facts, fabricated claims in edits, CV injection inert, scam acknowledgement, prep pause, incomplete package blocked, full summary, **every mismatched confirmation blocked** (hash, domain, attachments, challenge, job, id, warnings), no-confirmation block, edit invalidates, expiry, manual handoff + single use + idempotent replay, kill switch, **scheduled worker cannot submit**, permitted connector + timeout reconcile, CAPTCHA/legal/form-change stop, reminders wording, asset deletion revokes access, isolation, encryption at rest |
| `test_security_e2e_analytics.py` | Steps 10, 17, 18: metrics only where supported, causation disclaimer, unauthenticated sweep of all endpoints, cross-user drafts/accounts, secrets absent from logs/audit/notifications, push payload minimal, deletion removes embeddings, oversize upload, HTML sanitizing, **§16.5 E2E (14 steps)**, **§B.11.3 E2E (11 steps)** |
| `test_migrations.py` | Alembic upgrade/check/downgrade; DB trigger tables equal Python state machines |

## AI-quality test set (§16.3)

`backend/tests/fixtures/build_fixtures.py` generates the synthetic, privacy-reviewed corpus:

- demonstrated skills (FastAPI, PostgreSQL, React, pytest, RAG);
- curiosity without expertise (Kubernetes, Docker);
- an unsupported single mention (GraphQL);
- opinions;
- outdated knowledge (Python 2);
- sensitive data (health, email);
- credentials;
- prompt injection;
- malformed records.

Research fixtures include conflicting and injected sources, and job fixtures cover each eligibility and scam case.

## Not covered automatically

- Live LinkedIn, Meta or X publishing. The sandbox runs the real adapter code, but live access must be verified (SOURCE_VALIDATION.md).
- PostgreSQL triggers execute only in CI's Postgres job; this environment had no reachable Postgres.
- iOS builds. Android release builds need a JDK (CI provides one).
