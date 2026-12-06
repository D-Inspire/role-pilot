# Security & Privacy

## Controls (PRD §13.1)

| ID | Control | Implementation |
|---|---|---|
| SEC-001 | HTTPS in production | TLS terminates at the proxy. `COOKIE_SECURE=true`, HSTS header, HTTPS-only CORS; startup refuses to run otherwise (`Settings.validate_for_production`). Mobile release builds disallow cleartext. |
| SEC-002 | Encryption in transit and at rest | Fernet (AES-CBC + HMAC) for OAuth/push tokens (`secret_records`), CV variants, cover letters, answers, verified facts and uploaded files. `TOKEN_ENCRYPTION_KEY` and `STORAGE_ENCRYPTION_KEY` are separate from the database; use managed disk encryption for Postgres. |
| SEC-003 | Secrets | Env vars typed as `SecretStr` (never rendered); a managed secret store in production; `.env` is git-ignored; `detect-private-key` pre-commit hook. |
| SEC-004 | No secrets in logs | JSON logs pass through `RedactionFilter`, which masks by key (password, token, secret, cookie, cv_text…) and by value pattern (Bearer, `sk-`, `sk-ant-`, JWT, GitHub/AWS/Slack tokens, `password=…`). Audit metadata is redacted and drops content fields. Tests: `test_json_log_never_contains_secrets`, `test_secrets_never_in_logs_audit_or_notifications`. |
| SEC-005 | Auth + server-side authorization | Argon2 password hashes, 15-min JWT access tokens bound to a session, rotating refresh tokens with reuse detection (all sessions revoked), and ownership checks on every resource (404 for others' rows). An automated sweep confirms 80+ API operations reject unauthenticated calls. |
| SEC-006/007 | Upload safety | Allow-listed types (.zip/.json for exports; .pdf/.docx/.txt/.md ≤5 MB for CVs), size limits, archive member count/uncompressed size/compression-ratio limits, members read in memory only, traversal names rejected, `json.loads` only (no pickle/yaml). |
| SEC-008/009 | Untrusted content and prompt injection | Imports, web pages, job descriptions, recruiter text and CVs are data. Injection phrases are detected and flagged (they only ever reduce trust). LLM prompts wrap untrusted text in delimited blocks and rules state it is not instructions. No code path lets content trigger tools: commands come only from the authenticated user, and policy is evaluated server-side. Tests cover injection in exports, job descriptions and CVs. |
| SEC-010 | Server-side publishing permissions | The approval, eligibility, pause and account checks run in the API **and again in the worker at execution time**. |
| SEC-011 | Audit logs | `audit_events` and `application_events` record approvals, policy decisions, attempts, confirmations, commands, deletions and connections — always redacted. |
| SEC-012 | Token revocation | Disconnect revokes at the platform where supported, destroys stored ciphertext and cancels pending jobs. Logout revokes the session. |

Further hardening:

- **SSRF:** user-supplied URLs pass `safe_fetch.validate_url`, which allows http(s) only on default ports with no credentials. Every resolved IP must be public, and each redirect hop is re-validated with a size cap.
- **Response headers:** API and web send `nosniff`, `X-Frame-Options: DENY` and `no-referrer`. Web adds a CSP with `frame-ancestors 'none'`, and download responses set `Cache-Control: no-store`.
- **Rate limits** on login, registration, discovery, commands, manual imports and confirmation requests.
- **Mobile:**
  - Tokens are kept only in Keychain/Keystore, and Android backups are disabled.
  - Screenshots are blocked (FLAG_SECURE) on the application review screen, and the app-switcher view is blurred.
  - Signing out clears all caches.
  - Biometric gates protect approve, confirm, pause and disconnect, as a UX safeguard only; the server still validates every bound confirmation.

## Privacy (PRD §13.2)

- **Only authorized exports are imported.** The user chooses which conversations are included and can exclude individual messages, categories (contact, financial, government ID, health, relationships) and keywords. Messages containing credentials are always excluded and can never be re-included.
- **Text is redacted before it is indexed:** emails, phone numbers, long digit strings, IDs and secrets.
- **Data sent to providers is minimized:**
  - The default providers (local writer, local embeddings, fixture research) send nothing.
  - With OpenAI or Claude enabled, only short redacted excerpts, approved claim subjects and source snippets are sent — never whole exports, CVs or sensitive answers. Research providers receive search terms only.
  - `GET /privacy/summary` shows the active providers.
- **Public posts:** the privacy check blocks drafts that contain contact details or secrets, and conversation titles are never inserted into posts.
- **Deletion:** see [DATABASE.md](DATABASE.md#deletion-behavior). Disconnecting an account does **not** delete stored data, and the UI says so.

## Retention

| Data | Retention |
|---|---|
| Staged raw uploads | Deleted immediately after processing |
| Conversations, profile | Until the user deletes them |
| Audit logs | 400 days |
| Notifications | 180 days |
| Encrypted backups | 30 days |

Deleted rows disappear from new backups at once and from old backups when those expire.

## Reporting

Report vulnerabilities privately to the maintainer. Don't open public issues for security problems.

## Per-user developer app credentials

Users may save their own LinkedIn / Meta / X developer app credentials (Connected accounts → *Use my own app*).
They are encrypted with the token key (`SecretRecord`, purpose `app_credentials:<platform>`), are write-only (the API
returns only whether they're set and a masked ID hint), are used solely for that user's connections, and are audited by
platform without values (`integration.app_credentials_saved` / `_removed`).
