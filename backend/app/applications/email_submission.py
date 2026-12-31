"""Submit an application by email from the user's own mailbox (PRD v1.2 Phase 4, MAIL-007…018).

Flow: the policy engine decides whether email mode applies (``route``) → the confirmation is bound to the exact
email (``draft`` + ``binding_hash``) → after the user confirms, the worker re-checks everything and sends once
(``execute``) → the exact message is kept for the user's Sent messages view. An unclear outcome is never resent;
the user checks their Sent folder and tells RolePilot (``report_outcome``).
"""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.applications import documents
from app.applications.assets import EncryptedStorage
from app.core.config import get_settings
from app.core.errors import PolicyViolation
from app.mail import accounts, compose, send
from app.models.applications import Application, ApplicationConfirmation, ApplicationPackage
from app.models.jobs import JobListing
from app.models.mail import MailAccount, SentEmail
from app.models.user import User
from app.notifications.service import notify

ACTIVE_SEND = ("sending", "sent", "unclear")


@dataclass
class Route:
    account: MailAccount
    recipient: str


def route(db: Session, user: User, app: Application, listing: JobListing) -> tuple[Route | None, str | None]:
    """Email mode applies only when everything needed is in place; otherwise manual handoff, with the reason."""
    if not get_settings().email_submission_enabled:
        return None, "Sending by email isn't switched on for this RolePilot server."
    if listing.listing_status == "blocked_suspected_fraud" or listing.risk_level == "high":
        return None, ("This listing shows strong scam warning signs, so RolePilot won't email your CV. Apply on the "
                      "official page only if you've verified the employer.")
    if not app.recipient_email:
        return None, "Choose who to email this application to."
    acct = accounts.default_account(db, user)
    if acct is None:
        return None, "Connect a mailbox in Mailboxes to send applications by email."
    if acct.status != "connected":
        return None, f"Your mailbox {acct.email_address} needs reconnecting in Mailboxes."
    return Route(acct, app.recipient_email), None


def _facts(db: Session, user: User) -> dict[str, str]:
    from app.applications.package_builder import load_facts

    facts = {k: str(v) for k, v in load_facts(db, user).items() if v}
    facts.setdefault("full_name", user.display_name or "")
    return facts


def subject_for(app: Application, listing: JobListing, facts: dict[str, str]) -> str:
    return compose.clean_subject(app.email_subject) if app.email_subject else \
        compose.default_subject(listing.title, facts.get("full_name"))


def draft(db: Session, user: User, app: Application, listing: JobListing, pkg: ApplicationPackage,
          r: Route, *, style: dict[str, Any] | None = None, render: bool = False) -> compose.Draft:
    """``style`` defaults to the user's current CV style; the worker passes the confirmation's frozen snapshot."""
    from app.applications.cv_style_store import user_style
    from app.applications.cv_styles import style_hash

    facts = _facts(db, user)
    style = style if style is not None else user_style(db, user.id)
    name = facts.get("full_name", "")
    return compose.Draft(
        from_address=r.account.email_address, from_name=r.account.display_name or name, to_address=r.recipient,
        subject=subject_for(app, listing, facts), body=compose.body_text(pkg.cover_letter_text, facts),
        attachment_name=documents.filename("cv", name, listing.employer_name),
        # The binding covers the CV *content and design*; the PDF is rendered from them once, at send time.
        attachment=documents.render_cv(pkg.resume_text, name=name, style=style) if render else
        f"{name}\x1f{pkg.resume_text}\x1f{style_hash(style)}".encode())


def binding_hash(r: Route, d: compose.Draft) -> str:
    return d.binding_hash(str(r.account.id))


def check_limits(db: Session, user: User, app: Application) -> None:
    sent = db.scalar(select(SentEmail).where(SentEmail.application_id == app.id,
                                             SentEmail.status.in_(ACTIVE_SEND)).limit(1))
    if sent is not None:
        raise PolicyViolation("This application was already emailed. Check Sent messages.", code="already_emailed")
    since = datetime.now(UTC) - timedelta(hours=24)
    count = db.scalar(select(func.count()).select_from(SentEmail).where(
        SentEmail.user_id == user.id, SentEmail.created_at >= since, SentEmail.status.in_(ACTIVE_SEND))) or 0
    cap = get_settings().mail_send_daily_cap
    if count >= cap:
        raise PolicyViolation(f"You've reached today's limit of {cap} application emails. Try again tomorrow.",
                              code="daily_email_limit")


def preview(db: Session, user: User, app: Application) -> dict[str, Any]:
    """What would be sent right now, or why email isn't available — nothing is sent or confirmed."""
    from app.applications.policy import current_package

    listing = db.get(JobListing, app.job_listing_id)
    pkg = current_package(db, app)
    assert listing is not None
    r, reason = route(db, user, app, listing)
    if r is None or pkg is None:
        return {"available": False, "reason": reason or "This application has no package yet.", "email": None}
    d = draft(db, user, app, listing, pkg, r)
    return {"available": True, "reason": None, "email": {
        "from_address": d.from_address, "from_name": d.from_name, "to_address": d.to_address, "subject": d.subject,
        "subject_is_default": not app.email_subject, "body": d.body, "attachment_name": d.attachment_name,
        "provider": r.account.provider}}


def summary(d: compose.Draft, r: Route) -> dict[str, Any]:
    return {"from_address": d.from_address, "from_name": d.from_name, "to_address": d.to_address,
            "subject": d.subject, "body": d.body, "attachment_name": d.attachment_name, "provider": r.account.provider}


# ---------------------------------------------------------------- worker ----------------------------------
def _attention(db: Session, user: User, app: Application, title: str, body: str) -> None:
    notify(db, user.id, "application_outcome", title, body, dedup_key=f"app_email:{app.id}:{app.state}",
           resource_type="application", resource_id=app.id, severity="warning", deep_link=f"/applications/{app.id}")


def execute(db: Session, app_id: uuid.UUID) -> Application:
    """Worker step: re-validate everything against the used confirmation, then send exactly once."""
    from app.applications.policy import (
        _mark_submitted,
        _prefs,
        current_package,
        event,
        invalidate_confirmations,
        transition,
    )

    app = db.get(Application, app_id)
    if app is None or app.state != "confirmed_for_submission" or app.submission_mode != "email":
        return app  # type: ignore[return-value]
    user = db.get(User, app.user_id)
    listing = db.get(JobListing, app.job_listing_id)
    pkg = current_package(db, app)
    conf = db.get(ApplicationConfirmation, app.confirmation_id) if app.confirmation_id else None
    assert user is not None and listing is not None
    problems: list[str] = []
    r, reason = route(db, user, app, listing)
    if conf is None or not conf.used or conf.invalidated_at or conf.confirmed_at is None or not conf.email_binding_hash:
        problems.append("no valid user confirmation")
    if r is None:
        problems.append(reason or "email unavailable")
    if pkg is None or conf is None or pkg.id != conf.package_id or pkg.package_hash != conf.package_hash:
        problems.append("package changed after confirmation")
    if _prefs(db, user).submissions_paused:
        problems.append("submissions paused")
    if not problems and r and pkg and conf:
        if r.account.id != conf.mail_account_id or binding_hash(
                r, draft(db, user, app, listing, pkg, r, style=conf.cv_style_snapshot)) != conf.email_binding_hash:
            problems.append("the email changed after you confirmed it")
        else:
            try:
                check_limits(db, user, app)
            except PolicyViolation as exc:
                problems.append(exc.message)
    if problems:
        invalidate_confirmations(db, app, "; ".join(problems))
        app.last_error_code = "email_blocked"
        app.last_error_message = "Not sent: " + "; ".join(problems) + ". Review and confirm again."
        event(db, app, "submission_blocked", actor="worker", reasons=problems)
        db.commit()
        return app
    assert r is not None and pkg is not None
    assert conf is not None
    d = draft(db, user, app, listing, pkg, r, style=conf.cv_style_snapshot, render=True)
    msg_id = compose.message_id(app.idempotency_key or app.id.hex, r.account.email_address.rpartition("@")[2])
    msg = compose.build(d, msg_id)
    ref = EncryptedStorage().put(d.attachment)
    rec = SentEmail(user_id=user.id, application_id=app.id, mail_account_id=r.account.id, provider=r.account.provider,
                    from_address=d.from_address, to_address=d.to_address,
                    recipient_domain=d.to_address.rpartition("@")[2], subject=d.subject, body=d.body,
                    attachment_name=d.attachment_name, attachment_storage_ref=ref,
                    attachment_hash=hashlib.sha256(d.attachment).hexdigest(), attachment_size=len(d.attachment),
                    message_id=msg_id, status="sending")
    db.add(rec)
    transition(app, "submitting")
    db.commit()  # the "sending" record exists before the provider call, so a crash can never lead to a resend
    try:
        result = send.send(db, r.account, msg)
    except send.SendError as exc:
        rec.error = exc.message
        app.last_error_code, app.last_error_message = f"email_{exc.kind}", exc.message
        if exc.kind == "uncertain":
            rec.status = "unclear"
            transition(app, "outcome_unknown")
            app.outcome_status = "unknown"
            app.required_user_action = (f"Check the Sent folder of {d.from_address} for “{d.subject}”, then tell "
                                        "RolePilot whether it was sent. It won't be sent again automatically.")
            event(db, app, "email_unclear", actor="worker", provider=r.account.provider)
            _attention(db, user, app, f"Check your Sent folder: J-{listing.ref_number}",
                       "We couldn't confirm your application email was sent. Check your Sent folder.")
        else:
            rec.status = "failed"
            if exc.kind == "auth":
                r.account.status, r.account.last_error = "expired", exc.message
            # Definitely not sent: straight back to review with the reason, so fixing it and sending again is one step.
            transition(app, "needs_user_action")
            transition(app, "ready_for_review")
            app.required_user_action = None
            app.last_error_message = f"Not sent: {exc.message}"
            event(db, app, "email_failed", actor="worker", provider=r.account.provider, kind=exc.kind)
            _attention(db, user, app, f"Application email not sent: J-{listing.ref_number}", exc.message)
        db.commit()
        return app
    rec.status, rec.sent_at, rec.provider_message_id = "sent", datetime.now(UTC), result.provider_message_id
    _mark_submitted(db, app, result.provider_message_id or msg_id, "confirmed", "worker")
    event(db, app, "email_sent", actor="worker", provider=r.account.provider, recipient_domain=rec.recipient_domain)
    notify(db, user.id, "application_outcome", f"Application emailed to {listing.employer_name}",
           f"Sent from {d.from_address} to {d.to_address}. Replies will arrive in your inbox.",
           dedup_key=f"app_email:{app.id}:sent", resource_type="application", resource_id=app.id,
           deep_link=f"/applications/{app.id}")
    db.commit()
    return app


def report_outcome(db: Session, user: User, app: Application, sent: bool) -> Application:
    """After an unclear send, the user checked their Sent folder (MAIL-011)."""
    from app.applications.policy import _mark_submitted, event, transition

    rec = db.scalar(select(SentEmail).where(SentEmail.application_id == app.id, SentEmail.status == "unclear")
                    .order_by(SentEmail.created_at.desc()).limit(1))
    if app.state != "outcome_unknown" or app.submission_mode != "email" or rec is None:
        raise PolicyViolation("There's no unclear application email to report on", code="no_unclear_email")
    if sent:
        rec.status, rec.sent_at = "sent", datetime.now(UTC)
        _mark_submitted(db, app, rec.message_id, "user_reported", "user")
    else:
        rec.status = "failed"
        rec.error = "You reported it isn't in your Sent folder."
        transition(app, "failed")
        transition(app, "ready_for_review")  # back to review, so the user can confirm and send it again
        app.outcome_status = "none"
        app.required_user_action = None
        app.last_error_message = "You reported the email wasn't sent. Review it and confirm again to send it."
        event(db, app, "email_reported_not_sent")
    db.commit()
    return app
