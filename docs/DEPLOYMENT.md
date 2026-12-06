# Deployment

## Topology (production)

| Component | Recommendation |
|---|---|
| API | 2+ containers from `backend/Dockerfile` behind HTTPS at `API_BASE_URL` (TLS 1.2+, HSTS). Runs `alembic upgrade head` on start; for multiple replicas, run migrations as a one-off release job instead. |
| Worker | `celery -A app.workers.celery_app worker` — scale horizontally; `acks_late` + idempotent tasks make redelivery safe |
| Scheduler | **Exactly one** `celery … beat` instance |
| Database | Managed PostgreSQL 16 with `vector` extension, encryption at rest, PITR backups |
| Queue | Managed Redis with persistence (AOF) |
| Web | `web/Dockerfile` (Next.js); nginx routes `/api/v1/` on the web hostname directly to the API and other paths to Next.js, keeping browser API requests same-origin |
| Reverse proxy | Dedicated nginx service in the production Compose stack, with separate web/API hostnames and TLS certificates managed by certbot |
| Object storage | `STORAGE_DIR` on an encrypted persistent volume (blobs are additionally Fernet-encrypted); swap `EncryptedStorage` for S3/GCS with SSE if preferred |
| Secrets | Cloud secret manager → env vars: `SECRET_KEY`, `TOKEN_ENCRYPTION_KEY`, `STORAGE_ENCRYPTION_KEY`, provider/OAuth secrets, `FCM_SERVICE_ACCOUNT_JSON` |

The API **refuses to start** with `ENVIRONMENT=production` if any of these is wrong: dev secret key, missing encryption keys, SQLite database, insecure cookies, or non-HTTPS CORS.

## Environments

Dev, staging and production use **separate** databases, Redis, encryption keys and OAuth apps.

- **Staging** runs `INTEGRATIONS_MODE=sandbox` or designated test accounts. Policies and integrations are tested there first (§20).
- **Production** enables a platform flag only after `SOURCE_VALIDATION.md` is checked off.

## Release steps

1. CI green: backend (incl. Postgres migrations), contracts, web, web-e2e, mobile.
2. `alembic upgrade head` (release job).
3. Deploy the API, then workers, then beat, then web.
4. Smoke test: `GET /health/ready` returns 200 (DB + queue), sign in, the dashboard loads, emergency pause toggles.
5. Watch error rate, queue depth and publishing failures for 30 minutes.

## Monitoring & alerting

- **Health:** `/health` for liveness; `/health/ready` for readiness (DB and Redis).
- **Logs:** structured JSON on stdout with `correlation_id`. Ship to your log platform and alert on `level=ERROR`.
- **Alerts:**
  - publishing jobs in `failed`/`outcome_unknown` greater than 0 for 30 minutes;
  - job sources with `health_status=failing`;
  - Celery queue depth;
  - `ai_usage` cost above 80% of budget (already raised as in-app notifications);
  - p95 API latency above 2 s on dashboard endpoints.
- **Metrics endpoints:** `/api/v1/analytics/costs`, `/api/v1/jobs/metrics`, `/api/v1/analytics/quality`.

## Cost controls (§21)

- `MONTHLY_AI_BUDGET_USD` with `AI_HARD_STOP_ON_BUDGET=true`. At the cap, generation falls back to the local writer, and alerts fire at 50/80/100%.
- Research runs only on demand, and discovery is rate-limited to 10 runs per hour.
- Job sources respect their minimum intervals.

## Backups and restore

- Nightly logical backup (`pg_dump -Fc`) plus PITR, kept 30 days and encrypted.
- Back up `STORAGE_DIR` daily. Store the encryption keys **separately** from backups.
- **Restore drill (quarterly):** restore into a fresh staging DB, run `alembic upgrade head`, start the API, sign in, open an application package (proves decryption works) and list imports. Record the date in `RUNBOOK.md`.

## Credential rotation

| Credential | How to rotate |
|---|---|
| `SECRET_KEY` | Rotating it invalidates all sessions and download links (users sign in again). |
| `TOKEN_ENCRYPTION_KEY` | Disconnect and reconnect accounts, or run a re-encryption job: decrypt with the old key, encrypt with the new. `key_version` is stored on `secret_records`. |
| OAuth client secrets | Rotate in the provider console, then in the secret manager. |
| Compromised social token | Disconnect the account in RolePilot, which revokes at the platform too. |

## Mobile

See [MOBILE_RELEASE.md](MOBILE_RELEASE.md).
