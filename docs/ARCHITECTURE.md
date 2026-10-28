# Architecture

## Overview

```
Conversation exports ──► Import & privacy filters ──► Parser ──► Knowledge extraction ─┬─► Professional profile
                                                                                       └─► Knowledge base (pgvector)
Research providers ──► Topic discovery ──► Ranking ──► Personalized writer ──► Verification & risk ──► Policy engine
                                                                                   ├─► Approval queue
                                                                                   └─► Auto queue (only if eligible)
                                                         Publishing worker ──► LinkedIn | Facebook Pages | X (or manual copy)
                                                                              └─► Metrics & audit log

Profile + preferences ──► Scheduler (2×/day, user TZ) ──► Authorized job connectors ──► Normalize + dedup
  ──► Verification (freshness, domains, scam signals) ──► Explainable scoring ──► Job inbox ──► Command / user action
  ──► Package builder ──► Human review ──► Bound confirmation ──► Policy recheck ──► Permitted connector OR manual handoff
```

There is **one backend and two thin clients**. Every policy decision lives in the FastAPI backend and the Celery workers, and the web and Flutter clients only render server results (PRD Part D §D.1.1). Model-generated output never bypasses the policy engine: it is treated as content and checked like any other text.

## Backend modules (`backend/app/`)

| Module | Responsibility |
|---|---|
| `core/` | Settings (Pydantic, env-based), JSON logging with correlation IDs and secret redaction, auth deps, Fernet encryption, audit, idempotency, rate limiting, text safety helpers, skills taxonomy |
| `ingestion/` | Safe zip/JSON loading (no extraction to disk, zip-bomb and traversal guards), ChatGPT/Claude parsers, privacy filters, import service, deletion |
| `knowledge/` | Chunking + embeddings, retrieval (pgvector `<=>` on Postgres), sentence-level claim extraction, profile versions, content pillars |
| `research/` | Provider abstraction (fixture, HN, arXiv, Brave), source reliability, event vs. publication dates, evidence assessment, topic scoring `0.25R+0.20U+0.15T+0.15O+0.10D+0.15E`, discovery |
| `content/` | Versioned prompts, deterministic writer + optional LLM writer, platform rules, 10-point risk checks, draft lifecycle |
| `policy/` | Draft state machine, revision- and destination-bound approvals, auto-publish eligibility (§11.2), pauses |
| `integrations/` | Common adapter interface (§12.4), LinkedIn / Meta Pages / X adapters, sandbox simulator, OAuth + encrypted token vault |
| `publishing/` | Scheduler, atomic job claiming, worker with execution-time policy re-checks, idempotency keys, reconcile-before-retry |
| `analytics/` | Metrics where the API supports them, baseline-relative comparisons, recommendations, feedback learning (ranking only), costs |
| `jobs/` | Connector contract and authorized connectors, SSRF-safe fetcher, normalization, dedup, verification, scoring, scheduler, service |
| `applications/` | Encrypted asset storage, evidence-grounded package builder, confirmation policy and state machine, connectors (manual handoff), reminders |
| `commands/` | Deterministic NL → typed action parser; the command service evaluates policy itself and never accepts `allowed=true` from input |
| `notifications/` | In-app records plus optional FCM/email; deduplicated; payloads carry ids and labels only |
| `ai/` | Provider abstraction (local, OpenAI, Claude via the Anthropic SDK), usage and cost tracking, budget hard-stop |
| `workers/` | Celery app and beat schedule (publishing dispatch, lease recovery, reconciliation, job searches, reminders, metrics) |

Orchestration is a deterministic workflow, not an agent framework (§7.4). Each step has defined inputs and outputs and writes an audit record.

## Key decisions

- **Deterministic first, LLM optional.** The template writer only uses attributed research excerpts and approved claims, so the product is usable, testable and cost-free offline. LLM output goes through exactly the same checks.
- **Evidence comes only from the user's own messages.** Assistant replies in exports are AI output, not proof of skill. Signals are attributed per sentence, so "my team mentioned GraphQL" doesn't become a claim of experience.
- **Approvals are bound to `(revision, content hash, platform, account)`**, and auto-approvals also to `policy_version`. Any material edit or policy change invalidates them.
- **Reconcile before retry.** A timeout after a send, a 5xx after a send, or a crashed worker lease all mark the job `outcome_unknown`. The worker searches the platform for the post before anything is retried.
- **Applications use a separate confirmation model** (§B.3.3), not post approvals: a single-use challenge bound to job, destination domain, package hash and attachments hash, with a short expiry.
- **Database-level guards.** CHECK constraints on every status column, `enabled ⇒ terms approved` on job sources, unique keys for idempotency and slot runs, and PostgreSQL triggers that reject invalid draft and application transitions.
- **Encryption at rest.** OAuth and push tokens live in `secret_records` (Fernet), referenced by id. CV variants, cover letters, answers and verified facts are field-encrypted, and uploaded files are encrypted blobs. Keys are separate from the database.

## Clients

- **Web:** Next.js App Router, strict TS, Tailwind themed only through generated CSS variables, Zustand (in-memory access token), React Hook Form + Yup, Axios, SWR, Chart.js, React Icons. The API is proxied same-origin, so the refresh cookie is first-party `SameSite=Strict`.
- **Mobile:** Flutter, with feature-first `lib/features/<feature>/presentation` and `lib/core/{theme,network,security,routing,push,offline,ui}`.
  - **State:** Riverpod, chosen over Bloc for its smaller surface and easy test overrides.
  - **Routing and HTTP:** go_router with deep links (`rolepilot://app/...`), and dio with refresh, correlation and idempotency interceptors.
  - **Secrets and auth:** flutter_secure_storage for tokens, local_auth for biometric gates, `FLAG_SECURE` and an app-switcher blur on sensitive screens.
  - **Platform features:** url_launcher for the manual handoff, FCM push (optional), fl_chart.
- **Models:** generated from `openapi.json` by `packages/openapi/generate_dart.py`. It's dependency-free and avoids a Java toolchain in CI; the TS types come from the same file via openapi-typescript.

## Dependencies

Runtime dependencies are pinned in `backend/requirements.txt`, `web/package-lock.json` and `mobile/pubspec.lock`. Additions beyond the PRD stack, and why:

- `argon2-cffi` (password hashing)
- `cryptography` (Fernet authenticated encryption)
- `PyJWT`
- `feedparser` (RSS/Atom)
- `pypdf` (reading uploaded CV text)
- `email-validator`
- `anthropic` (official SDK for the optional Claude provider)
- `path_provider` (offline read cache)
