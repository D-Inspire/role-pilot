# Publishing Policy

## States (FR-056)

`draft → needs_review → approved → scheduled → publishing → published`. A draft can also become `failed`, `rejected` or `cancelled`. Transitions are enforced in `app/policy/state_machine.py` and by a PostgreSQL trigger. Every new or edited draft goes to `needs_review` unless the auto-publish policy fully qualifies it.

## Modes (§11.1)

| Mode | Behavior |
|---|---|
| **Manual (default)** | Every post needs your approval. |
| Conditional | Only categories you enable (e.g. `tutorial`) on platforms you enable may auto-publish, and only when every check passes. |
| Hybrid | Like conditional, but the "routine" categories (`tutorial`, `explainer` by default) also qualify. |

Automatic publishing is **off by default** and cannot be enabled before onboarding is completed (§6.3).

## Auto-publish eligibility (§11.2) — all must hold

1. Automatic publishing is enabled, in conditional or hybrid mode.
2. Not paused (globally, for the platform, or in the integration's settings).
3. The destination account is connected, enabled, unexpired and on the same platform.
4. The platform is enabled for automatic posts.
5. The category (and pillar, if restricted) is enabled.
6. All quality checks passed (`verification_status = passed`).
7. No mandatory-approval rule applies (`approval_requirement = auto_eligible`).
8. Risk is at or below the allowed level, with no hard-block flags.
9. Not already published.
10. Within the publishing window and not on an excluded day.
11. Content unchanged since the last validation.

The decision and any failed checks are written to the audit log. The worker re-checks eligibility at execution time.

## Mandatory human review (FR-061)

A draft always requires human approval when it has:

- risk above low;
- personal-experience statements;
- a sensitive subject;
- uncertain research (including sample data);
- any failed or warning check.

Drafts with **unsupported personal claims, privacy exposure, or a "breaking" label without recent multi-source evidence are blocked**. They can't be approved at all until edited. Other flagged drafts require an explicit "I reviewed the risk flags" acknowledgement.

## Approval binding and invalidation (§11.3)

An approval is bound to the draft revision, its content hash (text, thread parts and cited sources), the platform and the destination account. Automatic approvals are also bound to `policy_version`. Any material edit, regeneration or change of evidence invalidates the approval and cancels jobs relying on it, and the draft returns to `needs_review`. Whitespace-only edits are not material. Changing the policy bumps its version, so automatic approvals must be re-earned.

## Emergency controls (§11.4)

- **Pause everything:** one control on web and mobile pauses publishing and job submissions.
- **Pause a platform**, or disable or pause an integration in Settings.
- **Cancel** a schedule (the draft stays approved) or cancel the draft.
- **Disconnect** an account, which revokes its tokens and cancels its jobs.

A pause is enforced in the worker: queued jobs stay queued and are re-checked immediately before sending. Jobs already being sent may complete, and their outcome is reported.

## Duplicate prevention and recovery

- **One job per content:** each draft/account/content-hash combination maps to one job via a unique idempotency key.
- **Atomic claiming:** a job is claimed with a conditional update and a lease.
- **Uncertain outcomes:** a timeout or 5xx after sending, or a dead worker, marks the job `outcome_unknown`. Reconciliation then searches the platform for the exact text:
  - found → marked published;
  - verified absent → requeued once;
  - can't tell → the user is asked to resolve it (Published Posts → "It was published" / "It wasn't published — retry").
- **Retries:** transient errors before sending get bounded exponential retries, and rate limits reschedule at `retry-after`.

## Manual fallback (FR-072)

Every draft can be copied as text ready to paste. Once posted, mark it published with the post URL so history stays accurate. Facebook personal profiles always use this path.
