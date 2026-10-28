# Database

PostgreSQL 16 with the `vector` extension in every non-test environment. The pytest suite uses SQLite through portable column types: JSON→JSONB, embeddings→`vector(256)` on Postgres. The schema is managed by Alembic (`backend/alembic/versions/`), and `alembic check` runs in CI to prove the models and migrations match.

All tables use UUID primary keys and UTC `timestamptz` columns. Ownership is enforced through a `user_id` column, checked on every request (`core/deps.get_owned`), and unowned rows return 404.

## Tables

| Area | Tables |
|---|---|
| Accounts | `users` (settings, windows, exclusions, learned preferences), `auth_sessions` (hashed rotating refresh tokens) |
| Imports | `conversation_imports`, `conversations` (privacy status, tombstones), `conversation_messages` (content hash, inclusion flag, sensitive categories, injection flag) |
| Knowledge | `knowledge_chunks` (redacted text, embedding, source reference), `profile_claims`, `profile_versions` (snapshots), `content_pillars` |
| Research | `research_sources` (publication date ≠ event date, reliability), `research_topics` (score + breakdown, exclusion reasons, fingerprints) |
| Content & policy | `drafts`, `draft_revisions`, `approvals` (revision + hash + account + policy version, invalidation), `publishing_policies` (auto off by default) |
| Publishing | `secret_records` (encrypted tokens), `connected_accounts`, `oauth_states`, `publishing_jobs` (unique idempotency key, lease), `publishing_attempts`, `post_metrics` |
| System | `audit_events` (redacted), `idempotency_records`, `notifications` (unique dedup key), `device_tokens`, `command_logs`, `feedback_events`, `ai_usage` |
| Jobs (§B.8) | `job_search_preferences`, `job_sources`, `job_source_checkpoints`, `job_search_runs` (unique user+source+slot), `job_listings` (unique canonical URL, `ref_number` for J-123), `job_listing_sources` (provenance), `job_matches` (unique user+listing), `saved_searches`, `verified_facts` (encrypted) |
| Applications (§B.8) | `application_packages` (encrypted resume/cover letter/answers, package hash), `application_assets` (encrypted blob references), `applications` (unique user+job, idempotency key), `application_confirmations` (challenge hash, expiry, used/invalidated), `application_events`, `job_reminders` |

## Constraints that enforce policy in the database

- CHECK constraints on every enum-like column: draft/application/job/run status, platforms, risk levels, claim types, and more.
- `job_sources`: `enabled = false OR terms_review_status = 'approved'`. A source can't be enabled without a recorded review, even by direct SQL.
- Uniqueness covers the publishing idempotency key, one run per (user, source, schedule slot), one match per user/listing, and notification dedup keys.
- PostgreSQL triggers `rp_check_drafts_status_transition` and `rp_check_applications_state_transition` reject transitions not allowed by the state machines. Terminal states (`published`, `archived`) can't be left. `tests/test_migrations.py` keeps the trigger tables identical to the Python state machines.
- An HNSW index (`vector_cosine_ops`) on `knowledge_chunks.embedding`.

## Deletion behavior

- **Deleting conversations or an import** hard-deletes their messages, chunks and embeddings, and strips their evidence from claims. Claims left without evidence are deactivated unless the user approved them. Personal references in topics and drafts are removed, and a content-free tombstone stays so re-imports don't resurrect the data.
- **`POST /privacy/delete-derived`** removes all claims, pillars, versions and chunks.
- **Deleting an asset** destroys both encrypted blobs, revokes download links and invalidates confirmations that referenced it.

## Backups

See [DEPLOYMENT.md](DEPLOYMENT.md#backups-and-restore). Field-level encryption keys are stored outside the database, so a stolen dump alone doesn't expose tokens or application documents.
