# Applications

## States (JOB-015)

`discovered → shortlisted → preparing → ready_for_review → confirmed_for_submission → submitting → submitted`. Other states are `failed`, `needs_user_action` and `outcome_unknown`, and `rejected` or `archived` can be set from most states. These are enforced in `app/applications/policy.py` and by a PostgreSQL trigger.

## Package preparation (JOB-013/014/019)

Preparing an application builds a new package revision. **It never submits.** Every factual statement maps to evidence: approved profile claims, your uploaded CV, or verified facts you entered (stored encrypted).

| Part | Content |
|---|---|
| CV variant | Header from verified facts, a summary limited to evidenced skills, the relevant skills, and the *verbatim* experience and education sections from your CV. Missing parts become `[NEEDS YOUR INPUT: …]`. |
| Cover letter | Mentions only evidenced skills. Specific examples and motivation are placeholders you write. |
| Answers | Work authorization, sponsorship, salary, demographic, background-check and legal-attestation questions are **never auto-answered**. They are blank unless you supplied a verified value, and always need explicit review. |
| Requirements matrix | Each requirement is marked evidenced, adjacent, interest-only, gap, or needs-your-input. Years-of-experience requirements are never claimed. |
| Claim validation | Flags years, metrics, credentials or skills not traceable to your CV or facts — including in your own edits. |
| Checklist | What's still needed, the destination domain to confirm, unclear-eligibility and risk warnings. |

Listings with strong scam signals require an explicit acknowledgement before preparation; expired listings can't be prepared.

## Confirmation (§B.6, JOB-016/018)

1. `POST /applications/{id}/request-confirmation` works only when nothing required is missing and the listing is open. It returns the **complete** final package (employer, role, eligibility wording, destination domain, CV, cover letter, every answer and declaration, attachments with short-lived download links, and the revision and hash) plus a one-time challenge. It expires after 15 minutes by default.
2. `POST /applications/{id}/confirm-submit` must echo the confirmation id, challenge, job id, package hash, destination domain and attachments hash. The request is **blocked** if any of these holds:
   - wrong user or application, or a used, invalidated or expired confirmation;
   - challenge mismatch, a different job, a changed package or attachments, or a changed destination;
   - the listing closed, submissions are paused, required items are unresolved;
   - destination warnings (lookalike or mismatched domain, embedded instructions) were not acknowledged.
3. Any edit, cancellation, attachment deletion or pause invalidates outstanding confirmations.
4. After a valid confirmation the server routes the application:
   - **Manual handoff (default):** state becomes `needs_user_action`, and the official page URL is shown with its verified domain. You submit there, then "I submitted it" records `outcome_status = user_reported`.
   - **Permitted connector** (none confirmed in production): the worker re-validates everything, then submits with an idempotency key.
     - A reliable reference marks the application `submitted`.
     - A timeout marks it `outcome_unknown`, and reconciliation runs before any retry.
     - A CAPTCHA, legal attestation, changed form or missing answer moves it to `needs_user_action`.

Scheduled or background code paths can't submit: the worker requires a used, user-issued confirmation that matches the current package hash and destination.

## Kill switch

`POST /jobs/pause {scope: submissions|preparation|discovery|all}` stops new work immediately and reports in-flight submissions that can't be cancelled. Emergency pause in the clients pauses publishing and submissions together.

## Reminders

A deadline reminder fires 3 days before the deadline ("nothing has been submitted"). A follow-up fires 7 days after submission and is worded differently depending on whether the application was confirmed or user-reported. Reminders never imply a submission happened.

## Files

CVs and portfolios (.pdf/.docx/.txt/.md, ≤5 MB) are stored as encrypted blobs and accessed through 5-minute signed links. Deleting a file destroys both blobs at once, and affected packages need review again.
