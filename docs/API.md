# RolePilot API

Versioned REST API under `/api/v1`. The machine-readable contract is
[`packages/openapi/openapi.json`](../packages/openapi/openapi.json) (regenerate with `python backend/scripts/export_openapi.py`;
CI fails on drift). Interactive docs: `http://localhost:8000/docs` (disabled in production).

## Conventions

- **Auth:** `Authorization: Bearer <access token>` (15 min). Web refreshes via the httpOnly `rp_refresh` cookie; mobile sends `refresh_token` in the body. Refresh tokens rotate; replaying a rotated token revokes every session.
- **Errors:** `{"error": {"code", "message", "details"}}`. Policy blocks return **422** with a stable `code` (e.g. `approval_required`, `stale_revision`, `draft_blocked`, `package_changed`, `confirmation_expired`, `submissions_paused`). Unowned resources return **404** (no existence leak).
- **Idempotency:** send `Idempotency-Key` on approve, schedule, prepare-application and confirm-submit. Same key + same body replays the stored response; same key + different body → 409.
- **Correlation:** `X-Correlation-ID` is accepted and echoed; it appears in every log line.
- **Rate limits:** login 5/min per IP+email, discovery 10/h, commands 60/min, manual job import 20/h, manual search cooldown 5 min → 429.
- Clients never decide policy: the server evaluates approval validity, auto-publish eligibility, pauses and confirmation binding on every call.

## Endpoints


### analytics

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/v1/analytics/costs` | Analytics Costs |
| GET | `/api/v1/analytics/overview` | Analytics Overview |
| GET | `/api/v1/analytics/quality` | Analytics Quality |

### applications

| Method | Path | Purpose |
|---|---|---|
| DELETE | `/api/v1/assets/{asset_id}` | Delete Asset |
| GET | `/api/v1/applications` | List Apps |
| GET | `/api/v1/applications/{application_id}` | Get App |
| GET | `/api/v1/assets` | List Assets |
| PATCH | `/api/v1/applications/{application_id}/package` | Patch Package |
| POST | `/api/v1/applications/{application_id}/cancel` | Cancel |
| POST | `/api/v1/applications/{application_id}/confirm-submit` | Confirm Submit |
| POST | `/api/v1/applications/{application_id}/mark-submitted` | Mark Submitted |
| POST | `/api/v1/applications/{application_id}/reconcile` | Reconcile |
| POST | `/api/v1/applications/{application_id}/request-confirmation` | Request Confirmation |
| POST | `/api/v1/applications/{application_id}/state` | Set State |
| POST | `/api/v1/assets` | Upload Asset |
| POST | `/api/v1/assets/{asset_id}/download-link` | Download Link |

### audit

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/v1/audit` | Audit Log |

### auth

| Method | Path | Purpose |
|---|---|---|
| DELETE | `/api/v1/devices` | Unregister Devices |
| GET | `/api/v1/auth/me` | Me |
| GET | `/api/v1/settings` | Get Settings Route |
| PATCH | `/api/v1/settings` | Update Settings |
| POST | `/api/v1/auth/login` | Login |
| POST | `/api/v1/auth/logout` | Logout |
| POST | `/api/v1/auth/refresh` | Refresh |
| POST | `/api/v1/auth/register` | Register |
| POST | `/api/v1/devices` | Register Device |

### commands

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/v1/commands/{command_id}` | Get |
| POST | `/api/v1/commands` | Interpret only — nothing runs until /commands/{id}/execute is called. |
| POST | `/api/v1/commands/{command_id}/execute` | Execute |

### dashboard

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/v1/dashboard` | Cards for web + mobile Home (§6.2, §B.7.1, D.2.1). |
| POST | `/api/v1/onboarding/complete` | Complete Onboarding |

### drafts

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/v1/approvals/queue` | Unified review queue (web + mobile): drafts awaiting approval and applications ready for review. |
| GET | `/api/v1/drafts` | List Drafts |
| GET | `/api/v1/drafts/{draft_id}` | Get Draft |
| GET | `/api/v1/drafts/{draft_id}/hooks` | Hooks |
| GET | `/api/v1/drafts/{draft_id}/manual-copy` | Manual Copy |
| PATCH | `/api/v1/drafts/{draft_id}` | Edit |
| POST | `/api/v1/drafts` | Create |
| POST | `/api/v1/drafts/{draft_id}/approve` | Approve |
| POST | `/api/v1/drafts/{draft_id}/cancel` | Cancel |
| POST | `/api/v1/drafts/{draft_id}/feedback` | Feedback |
| POST | `/api/v1/drafts/{draft_id}/mark-published` | Manual-copy fallback: record that the user posted the approved text themselves. |
| POST | `/api/v1/drafts/{draft_id}/regenerate` | Regenerate |
| POST | `/api/v1/drafts/{draft_id}/reject` | Reject |
| POST | `/api/v1/drafts/{draft_id}/schedule` | Schedule |
| POST | `/api/v1/drafts/{draft_id}/submit-for-review` | Submit For Review |

### health

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Health |
| GET | `/health/ready` | Ready |

### imports

| Method | Path | Purpose |
|---|---|---|
| DELETE | `/api/v1/imports/{import_id}` | Delete Import |
| GET | `/api/v1/conversations` | List Conversations |
| GET | `/api/v1/conversations/{conversation_id}/messages` | List Messages |
| GET | `/api/v1/imports` | List Imports |
| GET | `/api/v1/imports/stats` | Stats |
| GET | `/api/v1/imports/{import_id}` | Get Import |
| PATCH | `/api/v1/conversations/{conversation_id}` | Set Privacy |
| PATCH | `/api/v1/messages/{message_id}` | Set Message |
| POST | `/api/v1/conversations/delete` | Delete Conversations |
| POST | `/api/v1/imports` | Upload an authorized ChatGPT or Claude export (.zip or conversations.json). |

### integrations

| Method | Path | Purpose |
|---|---|---|
| DELETE | `/api/v1/integrations/{account_id}` | Disconnect |
| GET | `/api/v1/integrations` | List Integrations |
| PATCH | `/api/v1/integrations/{account_id}` | Set Status |
| POST | `/api/v1/integrations/{account_id}/verify` | Verify |
| POST | `/api/v1/integrations/{platform}/connect` | Connect |

### jobs

| Method | Path | Purpose |
|---|---|---|
| DELETE | `/api/v1/jobs/saved-searches/{search_id}` | Delete Saved |
| GET | `/api/v1/jobs` | List Jobs |
| GET | `/api/v1/jobs/insights` | Insights |
| GET | `/api/v1/jobs/metrics` | Job Metrics |
| GET | `/api/v1/jobs/preferences` | Get Prefs |
| GET | `/api/v1/jobs/saved-searches` | List Saved |
| GET | `/api/v1/jobs/search-runs` | List Runs |
| GET | `/api/v1/jobs/sources` | List Sources |
| GET | `/api/v1/jobs/{job_id}` | Job Detail |
| POST | `/api/v1/jobs/manual` | Fallback for sources without programmatic access: paste a URL (and optionally the text). |
| POST | `/api/v1/jobs/pause` | Pause Jobs |
| POST | `/api/v1/jobs/preferences/refresh-skills` | Rebuild job skills from approved profile claims, default CV and user edits (JOB-001). |
| POST | `/api/v1/jobs/saved-searches` | Create Saved |
| POST | `/api/v1/jobs/search-runs` | Trigger Search |
| POST | `/api/v1/jobs/sources/{source_id}/enable` | Enable Source |
| POST | `/api/v1/jobs/sources/{source_id}/pause` | Pause Source |
| POST | `/api/v1/jobs/sources/{source_id}/terms-review` | Terms Review |
| POST | `/api/v1/jobs/{job_id}/dismiss` | Dismiss |
| POST | `/api/v1/jobs/{job_id}/feedback` | Feedback |
| POST | `/api/v1/jobs/{job_id}/prepare-application` | Build a draft package for review. This endpoint NEVER submits anything. |
| POST | `/api/v1/jobs/{job_id}/save` | Save |
| PUT | `/api/v1/jobs/preferences` | Put Prefs |

### notifications

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/v1/notifications` | List Notifications |
| POST | `/api/v1/notifications/read-all` | Mark All Read |
| POST | `/api/v1/notifications/{notification_id}/read` | Mark Read |

### privacy

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/v1/privacy/summary` | Privacy Summary |
| POST | `/api/v1/privacy/delete-derived` | Remove derived knowledge (claims, pillars, chunks/embeddings, topics) but keep imports. |

### profile

| Method | Path | Purpose |
|---|---|---|
| DELETE | `/api/v1/profile/facts/{fact_key}` | Delete Fact |
| GET | `/api/v1/knowledge/search` | Knowledge Search |
| GET | `/api/v1/profile` | Get Profile |
| GET | `/api/v1/profile/facts` | List Facts |
| PATCH | `/api/v1/profile/claims/{claim_id}` | Patch Claim |
| PATCH | `/api/v1/profile/pillars/{pillar_id}` | Patch Pillar |
| POST | `/api/v1/profile/analyze` | Generate/refresh the profile from approved (included) conversation data only. |
| POST | `/api/v1/profile/claims` | Add Claim |
| PUT | `/api/v1/profile/facts` | Put Fact |

### publishing

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/v1/publishing/jobs` | List Jobs |
| GET | `/api/v1/publishing/jobs/{job_id}/attempts` | Attempts |
| GET | `/api/v1/publishing/policy` | Read Policy |
| POST | `/api/v1/publishing/jobs/{job_id}/reconcile` | Reconcile |
| POST | `/api/v1/publishing/jobs/{job_id}/resolve` | Resolve |
| POST | `/api/v1/publishing/pause` | Emergency control. Enforced by the API *and* by workers at execution time. |
| PUT | `/api/v1/publishing/policy` | Update Policy |

### topics

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/v1/topics` | List Topics |
| GET | `/api/v1/topics/{topic_id}` | Get Topic |
| POST | `/api/v1/topics/discover` | Discover |
| POST | `/api/v1/topics/{topic_id}/action` | Topic Action |
| POST | `/api/v1/topics/{topic_id}/alternatives` | Alternatives |

Not in the schema (browser redirects / downloads): `GET /api/v1/integrations/{platform}/callback` (OAuth), `GET /api/v1/integrations/sandbox/authorize` (sandbox only), `GET /api/v1/assets/download?token=` (5-minute signed link), `GET /health`, `GET /health/ready`.
