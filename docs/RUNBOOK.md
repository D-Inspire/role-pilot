# Runbook

## Emergency: stop all automation

1. Web header or mobile Home → **Pause all automation** → confirm. This pauses publishing and job submissions server-side.
2. Or call the API directly: `POST /api/v1/publishing/pause {"paused": true}` and `POST /api/v1/jobs/pause {"scope": "all", "paused": true}`.
3. Workers honor the pause on their next check (they re-check immediately before every send). Jobs already being sent may complete; check Published Posts and `GET /publishing/jobs?status=publishing`.
4. To stop *all* background processing as well, scale the workers to 0. Jobs persist in the database and resume safely, because unfinished leases become `outcome_unknown` and are reconciled rather than retried.

## A post is `outcome_unknown`

The platform may or may not have published it. **Never retry blindly.**

1. Published Posts → **Check the platform**. This searches recent posts for the exact text.
2. If it was found, the job is marked published. If it is verifiably absent, the job is requeued once.
3. If it can't be determined (API error), look at the account manually and choose **It was published** (paste the URL) or **It wasn't published — retry**.

## A post failed

Read `last_error_category` and `last_error_message` on the job; attempts and diagnostics are under `/publishing/jobs/{id}/attempts`.

| Category | Action |
|---|---|
| `auth` / `permission` | Reconnect the account (Connected Accounts) and approve again if needed. |
| `rate_limited` | The job was rescheduled automatically. |
| `validation` | Edit the draft (this creates a new revision), approve, then schedule. |
| `not_supported` | Use manual copy. |

## Job source outage

Symptoms: a "Job source failed" notification, `health_status=failing` on Job sources, a run marked `failed` with `error_summary`.

1. Other sources are unaffected (each source runs in isolation) and duplicates aren't re-notified.
2. If the source is rate-limiting (429), do nothing; the source policy interval and backoff apply.
3. For persistent 401/403, the source's terms or access changed. **Pause the source** and re-review its terms (JOB_SOURCE_COMPLIANCE.md).
4. For malformed payloads, pause the source, capture a sample and fix the connector's `normalize`.
5. Resume the source. The next scheduled slot picks up from its checkpoint.

## Application outcome unknown

1. Application → **Check status** (`POST /applications/{id}/reconcile`).
2. If the connector confirms it, the application is marked submitted. Otherwise it moves to `needs_user_action`: check your email or the employer's portal.
3. Never confirm again until you're sure it wasn't received. A new confirmation always requires re-review.

## A user reports a suspected scam listing

Use job feedback "scam" (a suggestion to block the employer appears) and add the employer to Blocked employers. High-confidence patterns are blocked automatically. Never pay fees or send identity documents.

## Data deletion request

- Conversations: My Knowledge → delete, or `POST /conversations/delete`.
- Derived profile: Settings → Privacy → delete generated profile.
- CVs: Job preferences → delete.
- Full account: delete the `users` row (cascades) and purge the user's blobs in `STORAGE_DIR/assets`.
- Backups age out after 30 days. Record the request and its completion in the audit log.

## Secrets leaked

Rotate the affected secret (DEPLOYMENT.md → Credential rotation), disconnect and reconnect the affected social accounts, and review `audit_events` for unexpected `integration.*` / `publishing.*` events.

## Restore drill log

| Date | Operator | Result |
|---|---|---|
| — | — | Not yet performed (first drill required before production, see ACCEPTANCE.md) |
