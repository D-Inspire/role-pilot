# Release Acceptance Status (as of 2026-12-06)

Legend: ✅ met and tested · 🟡 implemented, needs real-world verification before production · ⏸ deferred (P2)

## §18 — v1.0 release criteria

| # | Criterion | Status | Evidence |
|---|---|---|---|
| 1 | Securely import & filter authorized exports | ✅ | `test_ingestion.py` (both formats, malicious archives, filters) |
| 2 | Editable, evidence-backed profile | ✅ | `test_every_claim_has_evidence_or_is_hypothesis` |
| 3 | User can approve/correct the profile | ✅ | `test_claim_correction_rejection_and_versioning` |
| 4 | Research discovers, scores, explains topics | ✅ | `test_discovery_outputs_ranked_explained_original_topics` |
| 5 | Useful platform-specific drafts | ✅ | `test_drafts_per_platform…`, ten-drafts milestone (`docs/samples/TEN_DRAFTS.md`) |
| 6 | Drafts retain research and personal evidence references | ✅ | draft metadata tests |
| 7 | Approval engine enforces policy | ✅ | `test_policy_publishing.py` |
| 8 | At least one platform publishes successfully | 🟡 | LinkedIn, Facebook Pages and X adapters publish via the sandbox simulator running the real adapter code. **A live test publication needs a LinkedIn developer app** (SOURCE_VALIDATION.md). |
| 9 | Other platforms addable via the adapter interface | ✅ | `integrations/base.py`; three adapters |
| 10 | Manual fallback for unsupported destinations | ✅ | `test_manual_copy_fallback` |
| 11 | Auto-publish off by default, instantly pausable | ✅ | `test_auto_publish_disabled_by_default`, `test_emergency_pause_blocks_queued_jobs_in_worker`, E2E |
| 12 | No uncontrolled duplicates on retry/failure | ✅ | timeout, 5xx, lease-recovery and idempotency tests |
| 13 | Sensitive information and credentials protected | ✅ | redaction, encryption-at-rest and secret-leak tests |
| 14 | Acceptance, security, recovery tests pass | ✅ | 231 backend + 21 web + 36 mobile tests (Playwright E2E suite runs against the live stack in CI) |
| 15 | Deployment, configuration, recovery docs | ✅ | DEPLOYMENT.md, RUNBOOK.md, `.env.example` |

## §B.13 — Jobs release criteria

| Criterion | Status |
|---|---|
| Configure global remote preferences; edit profile-derived skills | ✅ |
| Two scheduled runs/day with pause and manual-run controls and visible source health | ✅ scheduler, DST and idempotency tests. 🟡 needs a running beat process in deployment |
| Every listing has provenance, original URL, last-seen time and explicit eligibility status | ✅ |
| Duplicates and expired listings handled across runs and sources | ✅ |
| Ranking explainable; missing info never treated as a match | ✅ |
| Command the agent to shortlist, dismiss, or prepare | ✅ |
| Content grounded in verified evidence; nothing invented | ✅ |
| Submission impossible without fresh confirmation bound to job, destination and revision | ✅ (every §B.11.2 block case tested) |
| Unsupported flows fall back to manual handoff, never simulated submission | ✅ |
| Fraud warnings, injection defenses, terms controls, audit, privacy, pause tested | ✅ |
| Outages and uncertain outcomes visible; no duplicate applications | ✅ |
| Live sources enabled | 🟡 every live source awaits its recorded terms review (JOB_SOURCE_COMPLIANCE.md) |

## §D.5 — Platforms & design

| Criterion | Status |
|---|---|
| Web (Next.js + strict TS) and mobile (Flutter) on the same `/api/v1`; no policy logic in clients | ✅ |
| TS and Dart clients generated from one OpenAPI schema; CI fails on drift | ✅ (`api:check`, `generate_dart.py --check`) |
| Emergency pause works from web and mobile and reflects backend state | ✅ (Playwright + Flutter widget/integration tests) |
| Application confirmation shows the full package and is rejected server-side when stale | ✅ (web + mobile tests) |
| All colors from `tokens.json`; no pure black/white page backgrounds; contrast in CI | ✅ 60 pairs pass. ESLint forbids hex literals in web code; Flutter widgets use `AppColors` only |
| Status/risk/score never rely on color alone | ✅ |
| Push payloads carry nothing sensitive and deep-link correctly | ✅ unit-tested. 🟡 live FCM needs Firebase config |
| Light default, optional dark, reduced motion honored | ✅ |

## Appendix — master checklist

- [x] All P0 requirements (FR-001…064, FR-067…072, JOB-001…022) implemented and tested
- [x] All P1 requirements (FR-005/006, 015…017, 026…028, 039…041, 051…053, 065/066, 073…080, JOB-023…026, MOB-006…010, MOB-012) implemented
- [ ] P2 items, implemented or explicitly deferred:
  - FR-029 ✅ (re-analysis refreshes from new imports and respects user decisions)
  - FR-081 ✅ (recommendations)
  - JOB-027 ✅ (insights with a sample-size gate)
  - ✅ **FR-018** (partial) Claude memory notes (`memories.json`) import as labelled memory entries that only ever yield
    unverified hypotheses (`test_memory_notes_only_ever_produce_hypotheses`); project-document import remains ⏸
  - ✅ **FR-054** visuals, as **real, openly licensed photos** (Openverse/Pexels) with licence credit, approval binding and upload to LinkedIn, Facebook and X (`test_post_images.py`). AI-generated images are deliberately excluded.
  - ⏸ **MOB-011** share-intent import
- [x] Auto-publish off by default; application submission requires fresh bound confirmation; both pausable instantly via the backend
- [x] No fabricated personal claims, credentials or eligibility (generator + checker + tests)
- [x] No secrets, tokens, CVs or full exports in logs
- [x] Idempotency + reconciliation prove zero duplicate posts and applications (in tests)
- [ ] Per-source and per-platform terms review recorded: **pending, requires a human reviewer and developer accounts**
- [x] E2E acceptance (posting + jobs), security and recovery tests pass
- [ ] Backup restore tested and costs monitored in a real environment: **pending first deployment** (procedure in DEPLOYMENT.md)
- [x] Runbooks complete
- [x] Ten-drafts milestone validated before automation (`scripts/generate_sample_drafts.py`, CI-checked)

## Known gaps (not verifiable in the build environment)

1. **PostgreSQL-specific behavior.** The pgvector HNSW index, the transition triggers and `<=>` retrieval are covered by the CI Postgres job. They were not run locally because the local Postgres requires credentials that weren't available.
2. **Native mobile builds.** The Android release APK builds locally and runs on a physical device. iOS needs macOS.
3. **Live platform APIs.** LinkedIn, Meta, X, Remotive, Greenhouse, Lever, Hacker News, arXiv and Brave have not been exercised live; their contracts are tested with mocks and the simulator.

## Changes since 2026-10-27

| Area | Status |
|---|---|
| Web ↔ mobile parity: every web operation (sign-up, onboarding, knowledge, studio, applications, jobs, sources, accounts, settings) is in the Flutter app | ✅ `parity_test.dart` |
| Forgot / reset / change password on web and mobile; password show/hide on every auth form | ✅ `test_foundation_auth.py`, web + mobile tests |
| Claude split exports (`conversations-000.zip`, numbered files, JSON Lines), clear errors for the manifest and companion files, delete imports | ✅ `test_ingestion.py` |
| Large uploads: imports process in the background; dev proxy and nginx allow 200 MB and long requests | ✅ live-verified with a 16 MB export |
| Per-user developer app credentials for LinkedIn / Meta / X (encrypted, write-only, take priority over the shared app) | ✅ `test_users_bring_their_own_developer_app_credentials`; 🟡 live posting needs a real developer app |
| Mobile connections return to the app (`rolepilot://app/accounts`) | ✅ `test_mobile_connect_returns_to_the_app…` |
| Brand: logo, app icon (Android/iOS adaptive), splash screen, web favicon | ✅ `packages/brand` |
| Mobile redesign: emerald palette with a deep-green dark mode (`tokens.json` → `mobile`, 120 contrast pairs + brand-gradient check in CI), Poppins, page and tab transitions, reduce-motion honoured | ✅ token `--check`, golden + widget tests |

