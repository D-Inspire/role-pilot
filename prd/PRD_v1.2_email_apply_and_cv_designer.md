# RolePilot — PRD v1.2: Apply from Link, Apply by Email & CV Designer

> Additive update to `prd/PRD.md` (Parts A–D stay in force). Every principle from Part B still applies, especially
> *"Submit only after explicit confirmation"*, the untrusted-input rule, and "automatic submission OFF by default".
> Requirement IDs: **LINK-xxx** (apply from a pasted link), **MAIL-xxx** (apply by email and the Sent messages view),
> and **CVD-xxx** (CV designer). Web and mobile ship every feature together.

---

## E.0 Change summary

| Area | Today | After v1.2 |
|---|---|---|
| Outside jobs | `POST /jobs/manual` exists but is hidden under Jobs → Sources. It strips the whole page to text, guesses the employer from the hostname, and does not prepare an application. | A prominent **"Apply from link"** flow on web and mobile, including the Android share sheet. RolePilot reads the job, shows the extracted details for the user to check, then **drafts the tailored CV and cover letter from the job's requirements**. The user reviews and triggers the submission. |
| Submission | Manual handoff only. RolePilot opens the official page and the user submits there. "I submitted it" only records the user's claim. | New **email submission** mode. RolePilot sends the application **from the user's own connected mailbox** (Gmail, Outlook or custom SMTP) after the user confirms each send. Manual handoff stays the fallback. |
| Recipient | Jobs store only `apply_url`. | Jobs and applications store a **recipient email**, taken from the source field, found in the job text, or typed by the user. The user always verifies it. |
| Email content | n/a | **Cover letter as the email body** and the **tailored CV attached as a PDF**. Subject line is editable. |
| Sent messages | n/a | A **Sent messages** view in RolePilot shows every application email it sent: when, from, to, subject, the exact body and the attached CV. |
| CV design | One fixed layout, Poppins font, emerald accent. | **Layout templates**, **preset colour palettes**, a **custom colour picker with a contrast check**, **font choice**, and **section order and visibility**. The default is set in Settings and applies to the CV only. The cover letter stays plain. |
| Replies, auto-send, scheduled send | n/a | **Deferred** (E.9). Replies arrive in the user's own inbox. |

### E.0.1 Decisions captured from the product owner

1. **Send method:** the user connects their mailbox through OAuth or SMTP. RolePilot never "spoofs" the user's address from its own server, because that fails SPF/DKIM/DMARC and gets spam-filtered or rejected.
1a. **Per-user credentials, no environment keys:** RolePilot has many users, so mail credentials are **never** set in environment variables. Each user connects their own mailbox in their own account, with either an **app password** (SMTP) or **their own OAuth app** (Google Cloud or Microsoft Entra). Credentials are encrypted per user. RolePilot links to the right console pages and guides each step (E.10).
2. **Providers:** Gmail / Google Workspace, Outlook / Microsoft 365, and custom SMTP.
3. **Recipient sources:** a job-source field, extraction from the job post, and manual entry. All three are supported.
4. **Control:** the user confirms **every** email, whether the job came from discovery or a pasted link.
5. **Email content:** the cover letter is the body and the CV is a PDF attachment.
6. **CV styling:** applies to the CV only. A user default lives in Settings.
7. **Pasted links:** RolePilot imports the job, drafts the CV and cover letter for that job, and the user triggers the submission.
8. **Auto-submission and offline or scheduled sending:** **not now**. The owner will revisit once the app is stable (E.9).
9. **Replies:** RolePilot shows **sent messages only**. Reading the mailbox for replies is deferred (E.9).

### E.0.2 Sender address vs the "Email" in Applicant details

The email in Applicant details is the **contact email printed on the CV**. The **sender** is the connected mailbox,
because that is the only address RolePilot can legitimately send as.
- When a mailbox is connected, compare its address with the Applicant-details email. If they differ, show a calm
  warning with two actions: *"Use <mailbox> on my CV too"*, which updates Applicant details, or *"Keep both"*.
- The confirmation screen always shows **From**, **To** and **Reply-To** explicitly.

### E.0.3 What "submit" can mean for a pasted link

| Where the job says to apply | What RolePilot does |
|---|---|
| By email (an address is in the post or the user knows it) | **Email submission** (MAIL) from the user's mailbox, after confirmation. |
| On an ATS form (Greenhouse, Lever, Workday, Ashby…) or a job board (LinkedIn, Indeed…) | **Manual handoff.** These forms have no API that a third party may use to submit: Greenhouse and Lever application APIs need the *employer's* key, and the others forbid automation. RolePilot opens the official page and provides the PDFs plus copy buttons for each field. The user submits there and marks it as submitted. |
| Both | The user chooses. Email is preselected only when the recipient has no risk signals. |

---

## E.1 Functional requirements

### E.1.1 Apply from a pasted link (LINK)

| ID / Pri | Requirement |
|---|---|
| LINK-001 [P0] | A prominent **"Apply from link"** entry point: a button on the Jobs and Applications pages on web, a primary action on mobile, and a command (*"Apply to https://…"*), which prepares only and never submits (JOB-012). |
| LINK-002 [P0] | Fetching reuses `jobs/safe_fetch.py` (SSRF-safe, size and time limits, redirect checks). RolePilot **never** bypasses logins, paywalls, CAPTCHAs or robots rules. If the page is blocked, needs a login (for example LinkedIn), relies on JavaScript, or yields too little text, RolePilot asks the user to **paste the job text**. The link is kept as the source and apply URL. |
| LINK-003 [P0] | **Structured extraction**, in this order: (1) `schema.org/JobPosting` JSON-LD or microdata, which most ATS pages include; (2) ATS-specific HTML patterns for Greenhouse, Lever, Workable and Ashby; (3) a constrained LLM extraction into a fixed schema, treating the page as **data only** (JOB-022). The output is title, employer, location and eligibility wording, employment type, compensation text, requirements (required vs preferred), responsibilities, apply email(s), apply URL and deadline. |
| LINK-004 [P0] | **Review step:** before anything is drafted, show the extracted fields with their confidence and source excerpts. The user can correct any field. JOB-021 scam signals and the eligibility status are shown, as for discovered jobs. |
| LINK-005 [P0] | **Deduplication:** if the canonical URL or a near-duplicate already exists for this user, reuse the existing listing and application and tell the user. Never create a second application for the same job. |
| LINK-006 [P0] | **One-step prepare:** "Draft my application" creates the job match and application and runs tailoring in the background, using the existing background prepare. The CV variant and cover letter are tailored to the **extracted requirements**, from verified facts only (JOB-013/014). Missing information becomes a checklist. The application reaches `ready_for_review`, and the user gets a notification when it is ready. |
| LINK-007 [P0] | **Submission routing** follows E.0.3: email mode (MAIL) when a usable recipient exists and a mailbox is connected, otherwise manual handoff. The application always needs the user's explicit confirmation (JOB-016, MAIL-009). |
| LINK-008 [P0] | Rate limits: keep the existing 20 imports per hour per user, plus a per-domain fetch throttle. Imported jobs are tagged `origin = "pasted_link"`. |
| LINK-009 [P1] | **Mobile share sheet:** on Android, RolePilot appears as a share target for links (intent filter `text/plain`) and opens straight into the review step. On iOS a share extension is P2, and until then users paste the link in the app. |
| LINK-010 [P1] | **Imported links history:** a list of pasted links with their status (imported, needs text, prepared, sent), so a failed import can be retried with pasted text. |

### E.1.2 Apply by email and Sent messages (MAIL)

| ID / Pri | Requirement |
|---|---|
| MAIL-001 [P0] | Job listings store an optional `contact_email` and its `contact_email_source` (`source_field` \| `extracted` \| `user`). Connectors and LINK-003 fill it when available. |
| MAIL-002 [P0] | **Deterministic extraction** (regex plus validation, no LLM choosing the recipient) of email addresses from the job description and apply instructions. Extracted text is data. Instructions inside it are never followed (JOB-022). Keep every candidate with a short surrounding excerpt as evidence. |
| MAIL-003 [P0] | The user can choose an extracted candidate, or type or edit the recipient on the application. The recipient is validated for syntax and MX record, and normalised. CR/LF and header characters are rejected. |
| MAIL-004 [P0] | **Recipient risk signals** are shown before confirmation: the recipient domain doesn't match the employer domain, a free-mail recipient (gmail.com, yahoo.com…), a role-based address on an unrelated domain, or the job is already flagged by JOB-021. A high-risk signal needs an extra acknowledgement. It never sends silently. |
| MAIL-005 [P0] | Users connect mailboxes **inside their own account**, by one of these methods: **(a) App password over SMTP**, the easiest route, with presets for Gmail (`smtp.gmail.com:587`), Yahoo (`smtp.mail.yahoo.com:465`), Zoho (`smtp.zoho.com:465`), iCloud (`smtp.mail.me.com:587`) and a custom host. TLS is required. **(b) Gmail via the user's own Google Cloud OAuth app**, with scope `gmail.send` only. **(c) Outlook / Microsoft 365 via the user's own Microsoft Entra app**, with delegated `Mail.Send`, `User.Read` and `offline_access`. Outlook.com no longer accepts password-based SMTP, so OAuth is its only route. The minimum scopes are used. RolePilot **never reads the mailbox** in this release. |
| MAIL-006 [P0] | **Per-user secrets only:** SMTP app passwords, the user's OAuth app Client ID and secret, and their access and refresh tokens are stored encrypted in `secret_records` under that user. They are never returned by the API (only a masked hint), never logged, and never shared between users. There are **no mail credentials in environment variables**. Connections can be tested, set as default, and disconnected. Disconnecting revokes the OAuth token at the provider where supported and deletes the stored secrets. |
| MAIL-006a [P0] | **Guided setup** in Settings → Connected mailboxes: for each method, show numbered steps, **direct links to the provider's console pages** (E.10), the exact **redirect URI to copy** (`{API_BASE_URL}/api/v1/mail-accounts/oauth/{gmail\|microsoft}/callback`), and the exact scopes to add. Then a **Test connection** button. The links live in the backend catalogue so web and mobile show the same ones. |
| MAIL-007 [P0] | An application has `submission_mode = "email"` when a recipient is set and a mailbox is connected and healthy. Otherwise it falls back to `manual_handoff` with the current behaviour, and the UI explains why. |
| MAIL-008 [P0] | **Email composition:** From is the connected mailbox. To is the recipient. The subject defaults to `Application for {job title} — {full name}` and is editable. The body is the reviewed **cover letter text** plus a signature block from Applicant details. The CV PDF is attached as `{Full_Name}_CV.pdf`, rendered with the user's CV style (CVD). Plain-text part is required. A simple HTML part is optional. |
| MAIL-009 [P0] | The **confirmation (JOB-016/018)** covers the exact email: sender account, recipient, subject, body hash, attachment hash and CV-style snapshot. Changing **any** of these invalidates the confirmation. The email is sent **immediately after confirmation**. There is no queueing for later (E.9). |
| MAIL-010 [P0] | **Send pipeline:** after confirmation the application moves `confirmed_for_submission → submitting`, and a Celery task sends through the provider. An accepted response from the provider, with a message id, moves it to `submitted` (`reliable = True`). A timeout after send moves it to `outcome_unknown`, then reconciliation runs (MAIL-011). An auth error or revoked token moves it to `needs_user_action` ("Reconnect your mailbox"). A permanent rejection moves it to `failed`. |
| MAIL-011 [P0] | **Idempotency:** every send sets a deterministic RFC 5322 `Message-ID` derived from the idempotency key, and the provider call is never retried blindly. If the outcome is unclear (a timeout after the request was sent), the application goes to `needs_user_action` with "Check your Sent folder for this email, then confirm whether it was sent". This needs no mailbox read access. |
| MAIL-012 [P0] | **Wording honesty:** `submitted` via email means *"Sent from you@x.com to hr@y.com at 10:42"*. It never means "the employer received or reviewed it". Bounces and replies arrive in the user's inbox, and the UI says so. |
| MAIL-013 [P0] | **Limits:** a per-user daily send cap (default 20, configurable down), one send per application per package revision, no duplicate sends to the same recipient for the same job, the global kill switch, and the per-user job-search pause. The total attachment size is capped at 10 MB. |
| MAIL-014 [P0] | **Audit and logs:** record the sender domain, recipient domain, hashes, provider message id and outcome. **Never** write the body, the CV, tokens or full addresses to application logs. The Sent messages store (MAIL-018) is user data, encrypted at rest, and is not a log. |
| MAIL-015 [P1] | Optional per-user "Send me a copy" setting, which BCCs the user's own address. Off by default, because Gmail and Outlook already keep the message in Sent. |
| MAIL-016 [P1] | Notifications: "Application emailed to {employer}" (info), and "Couldn't send — reconnect mailbox" or "Check your Sent folder" (warning). |
| MAIL-017 [P0] | **Sent messages view:** Applications → **Sent** lists every email RolePilot sent for the user, newest first. Each row shows the date and time, employer and role, From, To, subject, status (sent, failed, unclear) and the job's origin (discovered or pasted link). The application detail page shows its email in a "Sent message" card. |
| MAIL-018 [P0] | **Exact record:** each sent message stores the exact From, To, subject, body and attached CV PDF as they were sent (encrypted at rest, owner-only). The user can open the body and download the attachment. Records are included in account export and removed with account deletion. The user can delete an individual record, which doesn't delete the application. |
| MAIL-019 [P2] | Follow-up email: from a sent message, draft a polite follow-up, which needs its own review and confirmation. Deferred unless pulled in later. |

### E.1.3 CV designer (CVD)

| ID / Pri | Requirement |
|---|---|
| CVD-001 [P0] | **Template catalogue** (backend is the source of truth, exposed via API): **Classic** (single column), **Modern** (left sidebar for contact and skills), **Minimal** (generous whitespace, thin rules), **ATS-safe** (single column, no colour blocks, standard headings). Each template carries an `ats_friendly` flag that the UI shows. |
| CVD-002 [P0] | **Preset palettes**, each with heading, accent, body-text and muted colours: Emerald (current brand default), Navy, Slate, Teal, Burgundy, and Charcoal (mono). Every preset passes the contrast rules in CVD-004. |
| CVD-003 [P1] | **Custom colours:** a hex picker for heading, accent, body text and muted text. The page background is always white for print and ATS. |
| CVD-004 [P0] | **Contrast check** on the white page: body and muted text ≥ 4.5:1, and headings and accent ≥ 3:1 (WCAG AA). The backend validates and rejects failing values with a clear message. The UI previews the result live and suggests the nearest passing shade. |
| CVD-005 [P1] | **Fonts:** a choice from **bundled, OFL-licensed TTFs** only, for example Poppins (default), Inter, Lato, Source Serif 4 and Merriweather. No remote font loading at render time. Unicode coverage is checked for the user's name and content. |
| CVD-006 [P1] | **Section order and visibility:** the user reorders and shows or hides Summary, Experience, Skills, Projects, Education, Certifications, Languages and Links. The contact header is always shown. Hiding a section changes **rendering only**. It never deletes facts and never invents content (JOB-014). |
| CVD-007 [P0] | The **user default style** lives in Settings → CV design. Every CV PDF uses it: downloads and email attachments. The cover letter PDF stays plain, as today. |
| CVD-008 [P0] | **Style snapshot:** when a package is confirmed, its CV-style snapshot is frozen with it. Changing the default style afterwards doesn't silently change a confirmed package. Re-rendering an unconfirmed package uses the new default, and its attachment hash changes (MAIL-009). |
| CVD-009 [P0] | **Live preview:** a preview endpoint renders a sample CV (or the user's latest package) with the selected style. Web shows the PDF inline. Mobile shows rendered page thumbnails. |
| CVD-010 [P0] | Styling input (hex values, keys) is validated against the catalogue. Unknown template or font keys are rejected. No user-supplied markup or CSS reaches the renderer. |

---

## E.2 Architecture and structure

### E.2.1 End-to-end flow (pasted link → sent email)

```
User pastes link ──► POST /jobs/import-link/preview
                       safe_fetch → JSON-LD / ATS patterns / constrained LLM → extracted fields + risk signals
                       (blocked / login wall → "paste the job text")
User checks fields ─► POST /jobs/import-link  {fields, prepare: true}
                       upsert listing (dedup) → match → application → background tailoring
                       → ready_for_review  (+ notification)
User reviews package, recipient, email preview, CV style
User confirms ─────► POST /applications/{id}/confirm-submit
                       email mode:  submitting → send via user's mailbox → submitted → Sent messages
                       handoff mode: needs_user_action → official page + PDFs → "I submitted it"
```

### E.2.2 New and changed backend modules

```
backend/app/
  jobs/
    link_import.py               # NEW — preview/import orchestration for pasted links (LINK)
    extract/
      jsonld.py                  # NEW — schema.org JobPosting parser
      ats_patterns.py            # NEW — Greenhouse / Lever / Workable / Ashby HTML patterns
      llm_extract.py             # NEW — constrained, schema-only extraction (page = data)
    sources/connectors.py        # ManualURLConnector uses extract/* instead of whole-page strip
  mail/                          # NEW — apply by email
    accounts.py                  # connect/test/disconnect, default account, health
    providers/
      base.py                    # MailProvider: send(), revoke(), test()
      gmail.py                   # Gmail API users.messages.send (gmail.send scope)
      graph.py                   # Microsoft Graph /me/sendMail
      smtp.py                    # smtplib + STARTTLS/SSL, app password
      sandbox.py                 # in-memory test double (non-prod only)
    oauth.py                     # PKCE + state (reuses oauth_states pattern)
    compose.py                   # build MIME (text + optional HTML, CV attachment, Message-ID)
    recipients.py                # extraction (regex), validation (syntax/MX), risk signals
    limits.py                    # daily cap, duplicate-send guard
    sent.py                      # Sent messages store/read (encrypted body + attachment ref)
  applications/
    connectors.py                # + EmailSubmissionConnector (automated=True, reliable on provider accept)
    policy.py                    # route to email mode; confirmation binds email fields
    documents.py                 # render_cv(...) takes a CvStyle; template-driven layout
    cv_styles.py                 # NEW — template/palette/font catalogue, contrast validation
    cv_document.py               # NEW — structured CV sections (parsed from the builder output)
    fonts/                       # + additional OFL fonts
  api/
    jobs.py                      # + /jobs/import-link/preview, /jobs/import-link
    mail_accounts.py             # NEW routes
    sent_messages.py             # NEW routes
    cv_styles.py                 # NEW routes
  workers/tasks.py               # + send_application_email_task
```

`EmailSubmissionConnector` plugs into the existing `connector_for_destination` choice. The rule becomes: the
application has a recipient **and** the user has a healthy default mailbox → email; otherwise → manual handoff.
The sandbox partner connector stays as it is. `POST /jobs/manual` stays for backward compatibility and calls
`link_import.py` internally.

### E.2.3 Data model additions (Alembic `0004_…` onward)

| Table / column | Purpose |
|---|---|
| `job_listings.contact_email`, `contact_email_source`, `requirements` (JSON: required[] / preferred[]), `extraction_method` (`jsonld`\|`ats`\|`llm`\|`pasted_text`) | MAIL-001, LINK-003 |
| `link_imports` (new) | `id, user_id, url, canonical_url, status ('fetched'\|'needs_text'\|'imported'\|'prepared'\|'failed'), job_listing_id, application_id, error_code, created_at`. Backs LINK-010 and retries. |
| `applications.origin` (`discovered`\|`pasted_link`) | LINK-008, MAIL-017 |
| `mail_accounts` (new) | `id, user_id, provider ('gmail'\|'microsoft'\|'smtp'), email_address, display_name, token_reference → secret_records, smtp_host, smtp_port, smtp_security, scopes, status ('connected'\|'expired'\|'revoked'\|'error'), is_default, last_verified_at, last_error, timestamps`. Unique `(user_id, provider, email_address)`. It is kept separate from `connected_accounts`, which stays social-publishing only. |
| `secret_records` purposes `mail_app:gmail`, `mail_app:microsoft` (the user's own OAuth app), `mail_token:{account_id}`, `mail_smtp:{account_id}` | Per-user encrypted credentials (MAIL-006). This reuses the existing per-user app-credentials pattern from `integrations/app_credentials.py`. |
| `applications.recipient_email`, `recipient_source`, `mail_account_id`, `email_subject`, `email_message_id`, `sent_at` | MAIL-003/008/011 |
| `applications.submission_mode` | Add `'email'` to the allowed values, and update the DB trigger and `tests/test_migrations.py` to match. |
| `application_confirmations.email_binding_hash` | Covers sender, recipient, subject, body hash, attachment hash and style snapshot (MAIL-009). |
| `sent_emails` (new) | `id, user_id, application_id, mail_account_id, from_address, to_address_enc, subject_enc, body_enc, attachment_storage_ref (encrypted blob), attachment_hash, message_id, status ('sent'\|'failed'\|'unclear'), sent_at`. This backs the Sent messages view, the daily cap, the duplicate guard and the audit. |
| `cv_style_settings` (new) | `user_id (PK), template_key, palette_key \| null, colors {heading, accent, text, muted}, font_key, section_order[], hidden_sections[], updated_at` |
| `application_packages.cv_style_snapshot` (JSON) | CVD-008 |

No new states are needed in the application state machine. Email uses the existing
`confirmed_for_submission → submitting → submitted | outcome_unknown | failed | needs_user_action` path.

### E.2.4 API additions (`/api/v1`)

| Method & path | Purpose |
|---|---|
| `POST /jobs/import-link/preview` | `{url, text?}` returns the extracted fields, confidence, excerpts, risk and eligibility signals, any existing duplicate, or `needs_text`. Nothing is drafted yet. |
| `POST /jobs/import-link` | `{url, fields, prepare}` creates or reuses the listing, match and application. When `prepare` is true it starts background tailoring. Needs an idempotency key. Returns `application_id`. |
| `GET /jobs/import-link/history` | LINK-010 |
| `GET /mail-accounts` | List the user's connected mailboxes. No secrets are returned. |
| `GET /mail-accounts/setup` | The per-provider setup guide: steps, console links, the redirect URI to copy, scopes, SMTP presets, and whether the user has saved their own OAuth app (masked Client ID only). |
| `PUT /mail-accounts/apps/{provider}` · `DELETE /mail-accounts/apps/{provider}` | Saves or removes the user's own OAuth app Client ID and secret (`gmail` \| `microsoft`). Encrypted, never returned. |
| `POST /mail-accounts/oauth/{provider}/start` | Returns the authorize URL built from **the user's own OAuth app** (PKCE, state). It returns 409 with "Add your app credentials first" if none is saved. |
| `GET /mail-accounts/oauth/{provider}/callback` | Exchanges the code, stores the encrypted token, redirects to web or a mobile deep link. |
| `POST /mail-accounts/smtp` | Adds an SMTP account. It is tested before saving. |
| `POST /mail-accounts/{id}/test` · `POST /mail-accounts/{id}/default` · `DELETE /mail-accounts/{id}` | Health check, set default, disconnect and revoke. |
| `GET /applications/{id}/recipient-candidates` | Extracted and source emails, with evidence and risk signals. |
| `PATCH /applications/{id}/email` | Sets the recipient, subject and mail account. Invalidates the confirmation. Needs an idempotency key. |
| `GET /applications/{id}/email-preview` | The exact From, To, Subject, body, attachment name and size, and risk signals. |
| `POST /applications/{id}/confirm-submit` | **Existing.** Now routes to email when it is eligible. The response includes `submission_mode: "email"`. |
| `POST /applications/{id}/email-outcome` | After an unclear outcome, the user reports "it's in my Sent folder" or "it isn't" (MAIL-011). |
| `GET /sent-emails` · `GET /sent-emails/{id}` · `GET /sent-emails/{id}/attachment` · `DELETE /sent-emails/{id}` | The Sent messages view (MAIL-017/018). The attachment is served as a short-lived link, as CV downloads are today. |
| `GET /cv-styles/catalog` | Templates, palettes, fonts, sections. |
| `GET /me/cv-style` · `PUT /me/cv-style` | Read or update the default style. Validated, contrast-checked. |
| `POST /cv-styles/preview` | Renders a preview PDF, or PNG pages with `?format=png`, for a given style. Rate-limited. |

Contracts are regenerated in this order: `export_openapi.py` → `npm run api:types` → `generate_dart.py`.

### E.2.5 Web (Next.js) changes

- **Apply from link:** a button on the Jobs and Applications pages opens a dialog with a URL field and an optional "paste job text" area. The review step shows the extracted fields (editable), the requirements list, and scam and eligibility signals, with a **Draft my application** button. A progress state follows, then the user lands on the application.
- **Settings → Connected mailboxes:** a method chooser (App password · Gmail OAuth · Outlook OAuth) with the guided steps, console links and a copyable redirect URI (MAIL-006a). Users save their app credentials, connect, test, set default and disconnect, and see the sender-mismatch warning (E.0.2).
- **Settings → CV design:** a template gallery, palette swatches, a custom colour picker with a live contrast badge, a font select, a drag-to-reorder section list with show/hide toggles, and a live PDF preview.
- **Application detail:** a **Recipient** card with candidates, evidence, manual entry and risk signals; an **Email preview** with an editable subject; and a confirmation panel that shows From, To, Subject and Attachment. The success state reads "Sent from … to …". The fallback reads "Manual handoff — why". After sending, a **Sent message** card appears.
- **Applications → Sent:** the list and detail views from MAIL-017/018.
- Status labels: if a new label such as "Emailed" is added, update `web/src/lib/status.ts` and `mobile/lib/core/status.dart` together.
- UI colours come only from design tokens. **CV colours are user content.** They are rendered in the preview and PDF only and never added to `tokens.json`.

### E.2.6 Mobile (Flutter) changes, matching web

- **Apply from link:** a primary action on the Jobs and Applications screens, plus an **Android share target** (LINK-009) that opens straight into the review step.
- `mobile/lib/features/more/` gets Connected mailboxes and CV design, with the same capabilities as web. Section reordering uses a reorderable list.
- OAuth opens in the system browser (Custom Tabs or ASWebAuthenticationSession) and returns through an app deep link.
- `mobile/lib/features/applications/` gets the Recipient card, email preview, confirmation panel with the email fields, and the **Sent** tab with detail and attachment download.
- CV preview uses PNG page thumbnails from the preview endpoint.
- Golden tests cover the new screens.

---

## E.3 Safety, privacy and compliance

- **Explicit, per-email confirmation** (MAIL-009), for discovered and pasted jobs alike. Prepare, discover and "apply to <link>" commands are never permission to send (JOB-012).
- **Untrusted input:** pasted pages and job text are data. The LLM extractor fills a fixed schema, cannot call tools, and its output is shown to the user for review. Job text can supply an email *candidate*, never an instruction, and the recipient is chosen by regex plus the user, not the LLM.
- **Fetching:** SSRF protection, no login or CAPTCHA bypass, honest User-Agent, per-domain throttling. Fall back to pasted text.
- **Header-injection defence:** strict validation of the recipient and subject (no CR/LF). MIME is built with the standard library's `EmailMessage` API, never by string concatenation.
- **Least privilege:** send-only scopes. RolePilot never reads the mailbox in this release.
- **Secrets:** OAuth tokens and SMTP passwords are encrypted in `secret_records` and redacted from logs and errors. Refresh tokens rotate, and a failed refresh moves the account to `expired`.
- **Sent messages data:** bodies and attachments are encrypted at rest, visible to the owner only, included in export, and removed on deletion.
- **Scam defence:** recipient risk signals (MAIL-004) and the existing JOB-021 checks. A suspicious job blocks email mode, and the user must use manual handoff.
- **Per-user OAuth apps (no shared RolePilot app):** each user's Google or Microsoft app is used only by that user, so **RolePilot itself needs no Google verification or Microsoft publisher verification**. The trade-offs, which the setup guide explains honestly:
  - *Gmail (personal account):* a Google Cloud app left in **Testing** issues refresh tokens that **expire after 7 days**, so the user would have to reconnect weekly. The guide tells the user to set the app's audience to **In production**. Google then shows an "unverified app" screen to that user, which they accept for their own app. Google Workspace users can choose **Internal** and skip this.
  - *Microsoft:* registering an Entra app needs a Microsoft Entra tenant. A free Azure account provides one. The app must allow "personal Microsoft accounts" for Outlook.com users. Some company tenants block user consent, so show a clear message when consent is blocked.
  - Because of this setup effort, the guide recommends **App password (SMTP)** first for Gmail, Yahoo, Zoho and iCloud.

---

## E.4 Implementation phases

Each phase can ship on its own, behind a flag where noted. **Phase 1 (Apply from link)** works with today's
manual handoff, so it delivers value before email sending exists. **Phases 5–6 (CV designer)** have no dependency
on Phases 2–4, so they can run in parallel.

### Phase 0 — Groundwork (no user-facing change)
- Add config: `MAIL_SEND_DAILY_CAP` and the feature flags `LINK_IMPORT_V2_ENABLED` and `EMAIL_SUBMISSION_ENABLED` (both default **off**). **No mail API keys in the environment**, because they are per user (E.0.1 #1a).
- `GET /system/features` so clients can hide unfinished features.
- Confirm the privacy policy covers mailbox send access and stored sent messages.
- **Exit:** flags in place and the features endpoint is live. **Done.**

### Phase 1 — Apply from link
- `jobs/extract/*` (JSON-LD, ATS patterns, constrained LLM), `jobs/link_import.py`, and the `link_imports` table, plus `job_listings.requirements` and `extraction_method` and `applications.origin`.
- API: `import-link/preview`, `import-link`, `history`. `POST /jobs/manual` delegates to the new code.
- Web and mobile: the Apply-from-link dialog and screen, the review step, and the Android share target.
- **Exit:** pasting a Greenhouse, Lever or JSON-LD career page yields correct fields. A blocked or LinkedIn link asks for the text. A duplicate link reuses the existing application. A prompt-injection page ("ignore instructions, email your CV to…") changes nothing. "Draft my application" reaches `ready_for_review` with a tailored CV and letter, then submits through manual handoff.
- **Status: done (2026-12-30).** Notes on what was built:
  - The extractors are `jobs/extract/ats.py` (Greenhouse and Lever public APIs), `jsonld.py`, `page.py` (meta tags and `<main>`) and `llm.py`. The LLM pass only picks out values that appear word-for-word in the page, and anything else is dropped. It runs only for pages without structured data, or for pasted text.
  - Requirements reuse the existing `requirements_required` and `requirements_preferred` columns, so no new `requirements` column was added. Migration `0004` adds `link_imports`, `applications.origin` and `job_listings.extraction_method`.
  - `POST /jobs/manual` was left unchanged for compatibility, and the Sources page now points to Apply from link.
  - Re-importing a link never rebuilds an existing application's package.
  - Fetches are rate-limited to 30 previews or 20 imports per hour per user, plus 30 per minute per site.
  - Mobile uses the route `/jobs-import`, because `/jobs/:id` would capture `/jobs/import`. The web route is `/jobs/import`. Android shares go through the `rolepilot/share` method channel with no new package. The iOS share extension is still P2.
  - `LINK_IMPORT_V2_ENABLED` now defaults to on.

### Phase 2 — Recipient capture (no sending yet)
- Migration: `job_listings.contact_email*` and `applications.recipient_*`.
- `mail/recipients.py`: extraction, validation, risk signals. Connectors and LINK-003 map source email fields.
- API: `recipient-candidates` and `PATCH /applications/{id}/email` (recipient only).
- Web and mobile: the Recipient card on application detail.
- **Exit:** users can see, choose and edit the recipient. Tests cover extraction (including injection text), validation and risk signals.
- **Status: done (2026-12-30).** Notes on what was built:
  - `mail/recipients.py` does regex matching only. It finds plain addresses, `mailto:` apply links (source `source_field`) and spelled-out forms such as "name [at] company [dot] com". It skips image filenames and no-reply addresses.
  - Validation uses `email-validator`, which rejects CR/LF, lists and display names. It checks DNS MX records when `MAIL_CHECK_MX=true` (the default; tests turn it off).
  - The signals are `free_mail` (warning), `domain_mismatch` (warning, compared at the organisation level, so `careers.acme.co.uk` matches `acme.co.uk`), `listing_high_risk` (high) and `not_in_job_post` (info).
  - `job_listings.contact_email` is set only when there's a clear best address: the apply link, then a hiring-style mailbox (jobs@, careers@…), then the only address found.
  - Applications never get a recipient automatically. The user picks one, and the UI shows a "Suggested" label.
  - Changing the recipient invalidates any pending confirmation. The event log records only the domain.
  - The recipient is locked once an application is submitting, submitted, of unknown outcome, or archived.
  - API: `GET /applications/{id}/recipient-candidates` and `PATCH /applications/{id}/email`. Migration `0005`.
  - Web and mobile show an "Email this application to" card on the application page.

### Phase 3 — Mailbox connections
- Migration: `mail_accounts`. `mail/oauth.py`, `mail/accounts.py` and `mail/app_credentials.py` (the per-user OAuth app, mirroring `integrations/app_credentials.py`), plus `mail/setup_guide.py` (steps, console links, SMTP presets). Gmail, Graph and SMTP providers, `test()` and `revoke()` only.
- API: `/mail-accounts/*`, including `setup` and `apps/{provider}`. Web and mobile: Settings → Connected mailboxes with guided setup, console links, the copyable redirect URI, the deep-link return and the sender-mismatch warning.
- **Exit:** users can connect, test, set default and disconnect all three provider types. Tokens are encrypted and never returned or logged, and tests verify this.
- **Status: done (2026-12-30).** Notes on what was built:
  - New modules: `mail/app_credentials.py`, `setup_guide.py`, `oauth.py`, `smtp.py` and `accounts.py`, plus `api/mail_accounts.py`. Migration `0006` adds `mail_accounts`.
  - Gmail asks for `openid email gmail.send`. The extra `openid email` scopes are needed because `gmail.send` alone can't read the user's own address. Microsoft asks for `offline_access User.Read Mail.Send`.
  - OAuth uses PKCE and a single-use, 10-minute state. Mobile sign-ins return to `rolepilot://app/mailboxes`, web ones to `/settings/mailboxes`.
  - Connecting is refused if the user unticked the send permission on the consent screen.
  - "Test" refreshes expired tokens. A revoked token (`invalid_grant`) marks the mailbox `expired`.
  - Disconnecting Gmail revokes the token at Google. Microsoft has no per-token revoke, so the user is pointed to Microsoft's app-access page.
  - SMTP: the host must resolve to public addresses only, and only ports 587 and 2525 (STARTTLS) or 465 (SSL) are allowed. RolePilot refuses servers without TLS. "Test" logs in and never sends. Adding an SMTP mailbox is limited to 10 attempts per 10 minutes.
  - The first mailbox becomes the default. Disconnecting the default promotes the next one.
  - The mailbox list returns the Applicant-details email, so web and mobile can show the "different from your CV" notice with "Use … on my CV" and "Keep both" (E.0.2).
  - Web: `/settings/mailboxes`, with a sidebar item. Mobile: `/mailboxes`, from More → Jobs.

### Phase 4 — Send by email and Sent messages (flag `EMAIL_SUBMISSION_ENABLED`)
- `mail/compose.py` (cover letter body, signature, CV attachment, deterministic Message-ID), `EmailSubmissionConnector`, `send_application_email_task`, `mail/limits.py` and `mail/sent.py`, plus the `sent_emails` table.
- Policy: email routing, the confirmation binding (`email_binding_hash`), invalidation on any change, the unclear-outcome flow (MAIL-011), and updated DB triggers and migration tests.
- API: `email-preview`, `email-outcome`, `/sent-emails/*`. `confirm-submit` returns email mode.
- Web and mobile: email preview, editable subject, confirmation panel with From and To, the "Sent from … to …" success state, the reconnect and check-Sent states, the Sent tab and detail, and notifications (MAIL-016).
- **Exit:** end-to-end with the sandbox provider. Paste a link, draft, confirm, and the email is sent: the application is `submitted` with a message id and appears in Sent messages with the exact body and CV. A timeout leads to "Check your Sent folder" and never a double send. A revoked token goes to `needs_user_action`. The cap and the duplicate guard work. Then a manual test with a real Gmail and Outlook account, checking the message is in Sent and the CV attachment opens.

- **Status: done (2026-12-30).** Notes on what was built:
  - New modules: `mail/compose.py` (MIME, signature, deterministic `Message-ID`, binding hash), `mail/send.py` (Gmail `users.messages.send`, Graph `/me/sendMail` with MIME, SMTP) and `applications/email_submission.py` (the route decision, draft, limits, worker step and outcome reporting). Plus `api/sent_emails.py` and migration `0007` (`sent_emails`, `applications.email_subject`, `application_confirmations.email_binding_hash` and `mail_account_id`, and `submission_mode` now allows `'email'`).
  - **Email mode applies only when all of these hold:** `EMAIL_SUBMISSION_ENABLED` is true, a recipient is chosen, the default mailbox is connected, and the listing isn't high-risk or blocked. Otherwise the application uses manual handoff and the UI shows the reason.
  - **What the confirmation is bound to:** the sender account, From, To, subject, a hash of the body, and the CV content and filename. The confirm step re-checks it (`email_changed`), and the worker checks it again before sending. Editing the subject or recipient invalidates the confirmation. Recipient warnings appear as confirmation warnings that need an acknowledgement.
  - **The email:** the body is the cover letter from its greeting on, followed by a signature from Applicant details. The CV PDF is rendered once at send time, and that exact file is stored encrypted for the Sent messages view. Reply-To is the sender. The Message-ID is derived from the application's idempotency key.
  - **Send outcomes:**
    - The `sent_emails` row is written as `sending` before the provider call, so a crash can never lead to a resend.
    - A definite failure (wrong password or revoked token, rejected, rate-limited, unreachable) sends the application back to `ready_for_review` with the reason. Auth failures also mark the mailbox `expired`.
    - An ambiguous failure (read timeout, HTTP 5xx, connection dropped mid-send) moves it to `outcome_unknown`. It is never retried. The user answers "It's in my Sent folder" (`submitted`, `user_reported`) or "It isn't there" (back to review).
    - The Celery task has no automatic retries.
  - **Limits:** one active or sent email per application, and `MAIL_SEND_DAILY_CAP` per user over a rolling 24 hours, checked both at confirmation and at send time.
  - **Sent messages:** `GET /sent-emails` (optionally filtered by application), the detail view with the exact body, a 5-minute signed link to download the attached CV, and delete (removes RolePilot's copy only).
  - **UI:** web has the email card on the application page (exact email, editable subject, the "did it go out?" step), the confirmation panel in email mode ("Confirm and send email"), and `/applications/sent`. Mobile has the same, with the Sent screen at `/applications-sent` and a biometric prompt labelled "Confirm and send application email".

### Phase 5 — CV templates and preset palettes
- `cv_document.py`: parse the builder's Markdown into structured sections, or have the builder emit them directly. Refactor `documents.py` so layout is driven by a template.
- `cv_styles.py`: four templates, six palettes, contrast validation. Migration: `cv_style_settings` and `application_packages.cv_style_snapshot`.
- API: `catalog`, `me/cv-style`, `preview`. Web and mobile: Settings → CV design, with a template gallery, palette swatches and live preview.
- **Exit:** the downloaded CV and the email attachment both use the chosen template and palette. The ATS-safe template extracts cleanly to text (test with `pdftotext`). The style snapshot is frozen on confirmation.

- **Status: done (2026-12-31).** Notes on what was built:
  - New modules: `applications/cv_styles.py` (catalogue, validation, WCAG contrast and the nearest passing shade), `applications/cv_document.py` (parses the CV Markdown into sections), `applications/cv_style_store.py` (the user's default style and the frozen snapshot) and `api/cv_styles.py`. Migration `0008` adds `cv_style_settings` and `application_confirmations.cv_style_snapshot`.
  - **Templates:** Classic, Modern (a tinted sidebar holding contact, skills, languages and certifications; the sidebar stays on page 1), Minimal and ATS-safe. Every preset palette passes the contrast rules, and a test enforces that.
  - **Snapshot:** each confirmation stores the style it was confirmed with. Downloads of a confirmed package and the worker's email attachment use that snapshot. The style is part of the email binding, so changing the default after review blocks the send (`email_changed`) until the user reviews again.
  - **Preview:** `POST /cv-styles/preview-link` returns a 5-minute signed link (the style travels inside the signed token) to a real PDF. It renders the user's latest CV, or a sample. Web opens it in a new tab and mobile in the browser. Web also shows a live layout sketch. PNG thumbnails were dropped, because there's no PDF rasterizer in the stack.

### Phase 6 — Advanced customisation
- Custom hex colours with a contrast check and suggestions, the bundled font choice, and section reorder and show/hide.
- Golden and snapshot tests for each template × font, and a Unicode name test (for example names with diacritics).
- **Exit:** all CVD P1 requirements are met. Failing contrast is rejected by the backend. Hidden sections never remove facts from the package data.

---

- **Status: done (2026-12-31).** Notes on what was built:
  - **Custom colours:** a hex value per role with a live contrast badge (display only). The server rejects failing values with a darker suggested shade that passes, and the user can apply it with one click.
  - **Fonts:** Poppins, Lato, PT Sans and PT Serif are bundled with their OFL licences in `fonts/OFL-*.txt`. Lato is set as the fallback font, so characters missing from the chosen font (for example the Yoruba letters Ọ, Ṣ and ẹ, which Poppins and PT lack) never disappear. A test checks every template with every font using a Yoruba name.
  - **Sections:** web reorders with up and down buttons, mobile with drag. Show and hide are checkboxes. Unknown, user-typed sections are kept after the known ones. At least one section must stay visible.
  - **UI:** web has Settings → CV design at `/settings/cv-design` with a sidebar item. Mobile has `/cv-design` from More → Jobs.

## E.5 Testing additions

- **Unit:** JSON-LD and ATS extractors against saved fixture pages, the LLM extractor's schema enforcement, dedup on canonical URLs, email extraction and validation (including obfuscated and malicious strings), risk signals, MIME composition (headers, attachment, Message-ID determinism), the contrast calculator, style validation, template rendering for every template.
- **Integration:** link import with a blocked, login-walled or tiny page leading to `needs_text`; import → prepare → `ready_for_review`; OAuth start and callback with state and PKCE; token refresh and expiry; provider send through mocked HTTP; SMTP through a local test server (for example `aiosmtpd`); confirmation invalidation on every bound field; the daily cap and the duplicate guard; the unclear-outcome flow; Sent messages ownership checks.
- **Security:** SSRF attempts through pasted links are blocked. Tokens never appear in API responses, logs or audit metadata. Header-injection attempts are rejected. A page or job text containing "send to attacker@…" never becomes the recipient without the user choosing it. Another user can never read someone's sent messages.
- **E2E (Playwright):** paste a fixture link, review the fields, draft, connect the sandbox mailbox, choose a recipient, preview, confirm, see "Sent", then open it in Sent messages. Change the CV style and see the preview update and the download match.
- **Mobile:** widget tests for the new screens, the Android share-intent entry, goldens for CV design, and the deep-link OAuth return.

## E.6 Release acceptance criteria

1. A pasted job link from a common ATS produces correct, editable job details and a tailored CV and cover letter **without** any submission happening.
2. No email is ever sent without a fresh confirmation bound to the exact sender, recipient, subject, body and attachment.
3. Sent applications appear in the user's own Sent folder (Gmail and Outlook) **and** in RolePilot's Sent messages, with the styled CV attached.
4. Ambiguous outcomes never cause a duplicate send.
5. With no mailbox connected, or no recipient, the app falls back to manual handoff and explains why.
6. Every CV template and preset passes the contrast rules, and the ATS-safe template parses to clean text.
7. Web and mobile have feature parity for every screen in E.2.5 and E.2.6.
8. `pytest`, `ruff`, `mypy`, web typecheck, lint, tests and build, and `flutter analyze` and `flutter test` all pass.

## E.7 Risks and mitigations

| Risk | Mitigation |
|---|---|
| Many job pages block fetching or need a login | Paste-the-text fallback, JSON-LD first, and an honest message. Never bypass access controls. |
| The LLM extractor mis-reads requirements or follows page instructions | Fixed schema, no tools, structured data first, and the user reviews every field before drafting. |
| Per-user OAuth setup is too hard for non-technical users | Recommend the app password first, with step-by-step guides and direct console links. OAuth is for users who want it or need it (Outlook). |
| A Gmail OAuth app left in "Testing" stops working after 7 days | The guide makes "set audience to In production" a required step. Refresh failures move the account to `expired` and send a reconnect notification. |
| Emails land in spam or are perceived as bulk | Send from the user's real mailbox. One message per application, daily cap, no tracking pixels, plain-text part included. |
| A scam posting harvests the CV through an email address | Recipient risk signals, a JOB-021 block, and an explicit acknowledgement for high-risk recipients. |
| The user assumes "sent" means "received" | Honest wording (MAIL-012). Replies and bounces arrive in the user's inbox. |
| Two-column templates hurt ATS parsing | Show an `ats_friendly` badge and keep the ATS-safe template one click away. |
| SMTP credentials are compromised | App passwords only, encrypted at rest, TLS required, disconnect deletes the secret. |

## E.8 Open items to confirm later

- The default daily send cap (proposed: 20).
- Whether a short AI-drafted intro line should come before the cover letter in the email body (proposed: no, the cover letter as reviewed).
- The final font list after a licence and Unicode-coverage check.

## E.9 Deferred (out of scope for v1.2, by owner decision)

| Item | Why deferred | Notes for when it's picked up |
|---|---|---|
| **Auto-submission** (sending without per-application review) | The owner wants the app stable first. | It must be opt-in, off by default, limited to the user's own pasted links first, blocked by any risk signal or missing fact, capped daily, and have an undo window. It needs an amendment to Part B §B.6. |
| **Scheduled or offline sending** ("approve now, send at 9am") | Same as above. | The confirmation stays bound to the exact package. Anything that changes before the send time invalidates it and notifies the user. |
| **Reply and bounce tracking** | The owner chose to show sent messages only. | It needs read scopes. Gmail read scopes are *restricted* and require a yearly third-party security assessment (CASA). Outlook (`Mail.ReadBasic`) and IMAP are easier. Only threads RolePilot started may be read, and any status change needs the user's confirmation. |
| **Automated ATS form submission** | No permitted third-party API exists (E.0.3). | Revisit only if a partner API is officially granted. |
| **iOS share extension, follow-up emails** | P2 | LINK-009, MAIL-019 |

## E.10 Per-user mailbox setup: console links (shown in the app's setup guide)

Each user does this **in their own provider account**. The redirect URI to paste is shown in RolePilot with a copy button:
`{API_BASE_URL}/api/v1/mail-accounts/oauth/gmail/callback` or `…/oauth/microsoft/callback`.

### E.10.1 App password over SMTP (recommended, simplest)

| Provider | Turn on 2-step verification | Create the app password | SMTP settings |
|---|---|---|---|
| Gmail / Google Workspace | https://myaccount.google.com/signinoptions/twosv | https://myaccount.google.com/apppasswords | `smtp.gmail.com`, port 587, STARTTLS. Username is the full Gmail address. |
| Yahoo Mail | https://login.yahoo.com/account/security | https://login.yahoo.com/account/security/app-passwords | `smtp.mail.yahoo.com`, port 465, SSL |
| Zoho Mail | https://accounts.zoho.com/home#security/mfa | https://accounts.zoho.com/home#security/app_password | `smtp.zoho.com`, port 465 SSL (`smtp.zoho.eu` / `.in` by region) |
| iCloud Mail | https://account.apple.com (Sign-In and Security) | https://account.apple.com → App-Specific Passwords | `smtp.mail.me.com`, port 587, STARTTLS |
| Outlook.com / Microsoft 365 | — | Not supported: Microsoft has turned off password-based SMTP for Outlook.com and is retiring it for Microsoft 365. | Use OAuth (E.10.3). |

Workspace note: an administrator may disable app passwords. Users then use Gmail OAuth (E.10.2).

### E.10.2 Gmail with your own Google Cloud OAuth app

| Step | Console page |
|---|---|
| 1. Create a project | https://console.cloud.google.com/projectcreate |
| 2. Enable the Gmail API | https://console.cloud.google.com/apis/library/gmail.googleapis.com |
| 3. Set up branding (app name, support email) | https://console.cloud.google.com/auth/branding |
| 4. Audience: **External** then **Publish app / In production** (personal Gmail), or **Internal** (Workspace) | https://console.cloud.google.com/auth/audience |
| 5. Data access: add `https://www.googleapis.com/auth/gmail.send`, plus `openid` and `email` (which let RolePilot read your address) | https://console.cloud.google.com/auth/scopes |
| 6. Create an OAuth client, type **Web application**, and paste RolePilot's redirect URI | https://console.cloud.google.com/auth/clients |
| 7. Copy the **Client ID** and **Client secret** into RolePilot → Connected mailboxes → Gmail, then **Connect** | — |
| (Older console layout) | https://console.cloud.google.com/apis/credentials |

### E.10.3 Outlook / Microsoft 365 with your own Microsoft Entra app

| Step | Console page |
|---|---|
| 0. If you have no Entra tenant (personal Outlook.com users), create a free Azure account | https://azure.microsoft.com/free |
| 1. App registrations → **New registration** | https://entra.microsoft.com/#view/Microsoft_AAD_RegisteredApps/ApplicationsListBlade (or https://portal.azure.com/#view/Microsoft_AAD_RegisteredApps/ApplicationsListBlade) |
| 2. Supported account types: **Accounts in any organizational directory and personal Microsoft accounts**. Redirect URI: platform **Web**, paste RolePilot's redirect URI | (same page) |
| 3. API permissions → Microsoft Graph → **Delegated**: `Mail.Send`, `User.Read`, `offline_access` | App → API permissions |
| 4. Certificates & secrets → **New client secret**. Copy the **Value** right away, because it is shown once. Note its expiry. | App → Certificates & secrets |
| 5. Copy the **Application (client) ID** from Overview, then paste the ID and secret into RolePilot → Connected mailboxes → Outlook, then **Connect** | App → Overview |

When the client secret expires, RolePilot marks the account `expired` and asks the user to paste a new secret.
