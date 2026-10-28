# RolePilot

RolePilot is a personal AI agent with two jobs, and you stay in control of both:

1. **Thought leadership.** It learns your professional identity from your *authorized* ChatGPT and Claude exports, researches relevant technology topics, and drafts evidence-backed posts for LinkedIn, Facebook Pages and X. Nothing is published without your approval unless you explicitly enable a narrow auto-publish policy.
2. **Remote job discovery.** It searches authorized job sources twice a day, ranks roles transparently and prepares honest application packages. **It never submits an application without your fresh, explicit confirmation of the exact package.**

> *Understand the person. Research the topic. Develop an original angle. Verify the claims. Publish within authorized boundaries.*
> *Discover broadly. Verify carefully. Rank transparently. Prepare honestly. Submit only after explicit confirmation.*

The full specification is in [PRD.md](PRD.md).

## Repository layout

| Path | What |
|---|---|
| `backend/` | FastAPI API, Celery workers, policy engine, Alembic migrations, pytest suite |
| `web/` | Next.js + TypeScript (strict) + Tailwind web app — the full-featured client |
| `mobile/` | Flutter companion app (Riverpod, go_router, dio) for iOS and Android |
| `packages/design-tokens/` | `tokens.json` (calm palette) plus generators for CSS variables, the Tailwind theme and Flutter `AppColors`, with a WCAG contrast check |
| `packages/openapi/` | `openapi.json` contract; generates TypeScript types (web) and Dart models (mobile) |
| `docs/` | Architecture, API, database, security, policy, jobs, applications, deployment and runbooks |

## Quick start (local, no external services)

```bash
# Backend: SQLite, inline background jobs, sandboxed social platforms, bundled sample data
cd backend
python -m venv .venv && .venv/Scripts/pip install -r requirements-dev.txt   # macOS/Linux: .venv/bin/pip
export DATABASE_URL=sqlite:///./dev.db CELERY_TASK_ALWAYS_EAGER=true INTEGRATIONS_MODE=sandbox
alembic upgrade head
python scripts/seed_dev.py           # demo@example.com / demo-password-123 + sample exports
uvicorn app.main:app --port 8000

# Web (new terminal)
cd web && npm install && npm run dev  # http://localhost:3000

# Mobile (new terminal; Android emulator reaches the host at 10.0.2.2)
cd mobile && flutter pub get && flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000
```

To run the full stack (PostgreSQL + pgvector, Redis, worker and beat): copy `.env.example` to `.env`, fill in the three secrets, then run `docker compose up --build`.

## What runs offline vs. what needs credentials

| Capability | Default (no keys) | With configuration |
|---|---|---|
| Drafting and profile analysis | Deterministic, evidence-only templates | OpenAI or Claude (`AI_PROVIDER`), with output still passing the same risk checks |
| Embeddings | Local feature-hashing | OpenAI embeddings |
| Research | Labeled sample sources | Hacker News (Algolia), arXiv, Brave Search |
| Social publishing | **Sandbox simulator** exercising the real adapter code | LinkedIn / Meta Pages / X **after** verifying API access and terms (capability flags default off) |
| Job sources | Labeled sample listings and manual URL import | Remotive, Greenhouse/Lever employer boards, RSS — each enabled only after a recorded terms review |
| Application submission | **Manual handoff** to the official page | Only via a permitted partner connector (none confirmed; see `docs/JOB_SOURCE_COMPLIANCE.md`) |

## Tests

```bash
cd backend && .venv/Scripts/python -m pytest          # 178 tests: unit, integration, security, E2E acceptance (§16.5, §B.11.3)
cd web && npm test && npx playwright test             # component tests; Playwright + axe on desktop & mobile viewports
cd mobile && flutter test && flutter test integration_test/app_flow_test.dart -d flutter-tester
node packages/design-tokens/scripts/build.mjs --check # WCAG contrast for every token pair + drift
```

See [docs/TESTING.md](docs/TESTING.md) for what each suite proves, and [docs/ACCEPTANCE.md](docs/ACCEPTANCE.md) for the release checklist status, including the items that still need real-world verification.
