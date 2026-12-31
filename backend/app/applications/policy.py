"""Application state machine, confirmation binding and submission policy (JOB-015 … JOB-019, §B.6).

Default is **prepare-and-wait**. Submission requires a fresh, explicit confirmation bound to one
job, one destination domain, one exact package hash and attachment set, issued to the
authenticated user and used once before it expires. Any material edit invalidates it. These
rules are enforced here, server-side; clients only display results and the command parser can
only *propose* actions.
"""

from __future__ import annotations

import re
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.base import get_llm_chain
from app.applications import package_builder as pb
from app.applications.connectors import SubmissionError, connector_for_destination
from app.core import audit
from app.core.config import get_settings
from app.core.errors import InvalidStateTransition, NotFoundError, PolicyViolation, ValidationFailed
from app.core.security import hash_token
from app.core.text import truncate
from app.jobs.normalization import domain_of
from app.models.applications import (
    Application,
    ApplicationAsset,
    ApplicationConfirmation,
    ApplicationEvent,
    ApplicationPackage,
    JobReminder,
)
from app.models.jobs import JobListing, JobMatch, JobSearchPreferences
from app.models.user import User
from app.notifications.service import notify

TRANSITIONS: dict[str, set[str]] = {
    "discovered": {"shortlisted", "preparing", "rejected", "archived"},
    "shortlisted": {"preparing", "rejected", "archived"},
    "preparing": {"ready_for_review", "failed", "rejected", "archived"},
    "ready_for_review": {"confirmed_for_submission", "preparing", "rejected", "archived", "needs_user_action"},
    "confirmed_for_submission": {"submitting", "needs_user_action", "ready_for_review", "rejected", "archived"},
    "submitting": {"submitted", "failed", "outcome_unknown", "needs_user_action"},
    "outcome_unknown": {"submitted", "needs_user_action", "failed"},
    "needs_user_action": {"submitted", "ready_for_review", "preparing", "rejected", "archived", "failed"},
    "failed": {"ready_for_review", "preparing", "rejected", "archived"},
    "submitted": {"archived"},
    "rejected": {"archived", "preparing"},
    "archived": set(),
}


def transition(app: Application, target: str) -> None:
    if app.state != target and target not in TRANSITIONS.get(app.state, set()):
        raise InvalidStateTransition(f"Application cannot move from '{app.state}' to '{target}'",
                                     details={"from": app.state, "to": target})
    app.state = target


def event(db: Session, app: Application, event_type: str, actor: str = "user", **meta: Any) -> None:
    from app.core.logging import redact

    db.add(ApplicationEvent(user_id=app.user_id, application_id=app.id, event_type=event_type, actor_type=actor,
                            event_metadata_redacted=redact(meta)))
    audit.record(db, user_id=app.user_id, event_type=f"application.{event_type}", resource_type="application",
                 resource_id=app.id, actor_type=actor, metadata=meta)


def _prefs(db: Session, user: User) -> JobSearchPreferences:
    from app.jobs.service import get_preferences

    return get_preferences(db, user)


def current_package(db: Session, app: Application) -> ApplicationPackage | None:
    return db.get(ApplicationPackage, app.package_id) if app.package_id else None


def invalidate_confirmations(db: Session, app: Application, reason: str) -> int:
    now = datetime.now(UTC)
    n = 0
    for c in db.scalars(select(ApplicationConfirmation).where(ApplicationConfirmation.application_id == app.id,
                                                              ApplicationConfirmation.invalidated_at.is_(None),
                                                              ApplicationConfirmation.used.is_(False))).all():
        c.invalidated_at, c.invalidation_reason = now, reason
        n += 1
    if app.state == "confirmed_for_submission":
        app.state = "ready_for_review"
        app.confirmation_id = None
    return n


TAILORING_PENDING = "AI tailoring in progress"
TAILORING_UNAVAILABLE = "AI tailoring unavailable — this is the standard version"
PLACEHOLDER_RE = re.compile(r"\[NEEDS YOUR INPUT: ([^\]]+)\]")


def compute_unresolved(resume_text: str, cover: str, answers: list[dict[str, Any]]) -> list[str]:
    items = [f"Fill in: {m}" for m in PLACEHOLDER_RE.findall(resume_text + "\n" + cover)]
    items += [f"Answer required: {a['question']}" for a in answers
              if a.get("required") and not str(a.get("answer", "")).strip()]
    return list(dict.fromkeys(items))


# ------------------------------------------------------------------ preparation -----------------
def prepare(db: Session, user: User, listing: JobListing, *, resume_asset_id: uuid.UUID | None = None,
            acknowledge_risk: bool = False, actor: str = "user") -> Application:
    """Build a draft package and move to ready_for_review. NEVER submits (JOB-012)."""
    prefs = _prefs(db, user)
    if prefs.preparation_paused:
        raise PolicyViolation("Application preparation is paused", code="preparation_paused")
    if listing.listing_status in ("expired", "closed"):
        raise PolicyViolation(f"This listing is {listing.listing_status}", code="listing_not_open")
    if (listing.listing_status == "blocked_suspected_fraud" or listing.risk_level == "high") and not acknowledge_risk:
        raise PolicyViolation("This listing shows strong fraud-risk signals. Review the warnings; set "
                              "acknowledge_risk=true only if you've verified the employer independently.",
                              code="suspected_fraud", details={"flags": [f["code"] for f in listing.risk_flags or []]})
    app = db.scalar(select(Application).where(Application.user_id == user.id,
                                              Application.job_listing_id == listing.id))
    if app is None:
        app = Application(user_id=user.id, job_listing_id=listing.id, state="discovered",
                          destination_url=listing.apply_url, destination_domain=domain_of(listing.apply_url))
        db.add(app)
        db.flush()
    if app.state in ("submitting", "submitted", "outcome_unknown"):
        raise PolicyViolation(f"Application is already {app.state}", code="already_in_progress")
    if app.state != "preparing":
        transition(app, "preparing")
    pkg = _build_package(db, user, listing, app, resume_asset_id=resume_asset_id, concise=False)
    transition(app, "ready_for_review")
    m = db.scalar(select(JobMatch).where(JobMatch.user_id == user.id, JobMatch.job_listing_id == listing.id))
    if m and m.status in ("new", "seen", "saved"):
        m.status = "shortlisted"
    _schedule_deadline_reminder(db, app, listing)
    event(db, app, "package_prepared", actor, revision=pkg.revision, unresolved=len(pkg.unresolved_questions))
    notify(db, user.id, "package_ready", f"Package ready for review: J-{listing.ref_number}",
           f"{listing.title} at {listing.employer_name}. Nothing has been submitted.",
           dedup_key=f"package_ready:{app.id}:{pkg.revision}", resource_type="application", resource_id=app.id,
           deep_link=f"/applications/{app.id}")
    db.commit()
    _queue_tailoring(app, pkg)
    return app


def _default_resume(db: Session, user: User, asset_id: uuid.UUID | None) -> ApplicationAsset | None:
    if asset_id:
        a = db.get(ApplicationAsset, asset_id)
        if a is None or a.user_id != user.id or a.deleted_at:
            raise NotFoundError("Resume not found")
        return a
    return db.scalar(select(ApplicationAsset).where(ApplicationAsset.user_id == user.id,
                                                    ApplicationAsset.asset_type == "resume",
                                                    ApplicationAsset.is_default_resume.is_(True),
                                                    ApplicationAsset.deleted_at.is_(None)))


def _build_package(db: Session, user: User, listing: JobListing, app: Application, *,
                   resume_asset_id: uuid.UUID | None, concise: bool) -> ApplicationPackage:
    resume = _default_resume(db, user, resume_asset_id)
    ev = pb.gather_evidence(db, user, resume)
    matrix = pb.requirement_matrix(listing, ev)
    resume_text, cover, answers, unresolved = pb.build_draft(listing, ev, matrix, concise)
    attachments = [{"asset_id": str(resume.id), "filename": resume.filename, "content_hash": resume.content_hash,
                    "type": "resume"}] if resume else []
    pending = TAILORING_PENDING if not concise and get_llm_chain() else None
    return _save_revision(db, user, listing, app, resume, resume_text, cover, answers, matrix, attachments,
                          unresolved, ev, note=pending)


def _queue_tailoring(app: Application, pkg: ApplicationPackage) -> None:
    """AI polish takes tens of seconds, so it runs in the worker after the request has committed."""
    if pkg.generation_notes == TAILORING_PENDING:
        from app.workers.tasks import tailor_application_package

        tailor_application_package.delay(str(app.id), pkg.revision)


def tailor_package(db: Session, app_id: uuid.UUID, revision: int) -> int | None:
    """Background step: replace the instant package with the AI-tailored one — but only if the user hasn't edited,
    regenerated or moved on in the meantime. Returns the new revision, or ``None`` when nothing changed."""
    app = db.get(Application, app_id)
    pkg = current_package(db, app) if app else None
    if app is None or pkg is None or pkg.revision != revision or pkg.generation_notes != TAILORING_PENDING:
        return None
    listing = db.get(JobListing, app.job_listing_id)
    user = db.get(User, app.user_id)
    if listing is None or user is None:
        return None
    resume = db.get(ApplicationAsset, pkg.resume_asset_id) if pkg.resume_asset_id else None
    ev = pb.gather_evidence(db, user, resume)
    result = pb.build_ai_version(db, user, listing, ev, pkg.requirement_matrix_json)
    db.refresh(app)
    pkg = current_package(db, app)  # re-check: the model call took a while
    if pkg is None or pkg.revision != revision or pkg.generation_notes != TAILORING_PENDING             or app.state != "ready_for_review":
        db.rollback()
        return None
    if result is None:
        pkg.generation_notes = TAILORING_UNAVAILABLE
        db.commit()
        return None
    resume_text, cover, answers, unresolved, model = result
    invalidated = invalidate_confirmations(db, app, "package tailored")
    transition(app, "preparing")
    new_pkg = _save_revision(db, user, listing, app, resume, resume_text, cover, answers, pkg.requirement_matrix_json,
                             pkg.attachments, unresolved, ev, note=f"Tailored with {model}")
    transition(app, "ready_for_review")
    event(db, app, "package_tailored", "system", revision=new_pkg.revision, confirmations_invalidated=invalidated)
    db.commit()
    return new_pkg.revision


def regenerate(db: Session, user: User, app: Application) -> ApplicationPackage:
    """Rebuild the package from the latest Applicant details and CV. Like any edit it invalidates earlier
    confirmations and never submits."""
    if app.state in ("submitting", "submitted", "outcome_unknown", "archived"):
        raise PolicyViolation(f"Cannot regenerate an application that is {app.state}", code="invalid_state")
    if _prefs(db, user).preparation_paused:
        raise PolicyViolation("Application preparation is paused", code="preparation_paused")
    listing = db.get(JobListing, app.job_listing_id)
    if listing is None:
        raise NotFoundError("Job listing not found")
    prev = current_package(db, app)
    invalidated = invalidate_confirmations(db, app, "package regenerated")
    if app.state != "preparing":
        transition(app, "preparing")
    pkg = _build_package(db, user, listing, app, resume_asset_id=prev.resume_asset_id if prev else None,
                         concise=False)
    transition(app, "ready_for_review")
    event(db, app, "package_regenerated", revision=pkg.revision, confirmations_invalidated=invalidated)
    db.commit()
    _queue_tailoring(app, pkg)
    return pkg


def _save_revision(db: Session, user: User, listing: JobListing, app: Application, resume: ApplicationAsset | None,
                   resume_text: str, cover: str, answers: list[dict[str, Any]], matrix: list[dict[str, Any]],
                   attachments: list[dict[str, Any]], unresolved: list[str], ev: pb.Evidence,
                   note: str | None = None) -> ApplicationPackage:
    unresolved = sorted(set(unresolved) | set(compute_unresolved(resume_text, cover, answers)))
    prev = current_package(db, app)
    revision = (prev.revision + 1) if prev else 1
    if prev:
        prev.status = "superseded"
    issues = pb.validate_claims({"resume": resume_text, "cover_letter": cover,
                                 "answers": "\n".join(a.get("answer", "") for a in answers)}, ev,
                                ignore=[listing.title, listing.employer_name])
    risk_flags = [f for f in listing.risk_flags or [] if f.get("severity") in ("high", "warning")]
    pkg = ApplicationPackage(
        user_id=user.id, job_listing_id=listing.id, revision=revision, resume_asset_id=resume.id if resume else None,
        resume_text=resume_text, cover_letter_text=cover, answers_json=answers, requirement_matrix_json=matrix,
        unresolved_questions=sorted(set(unresolved)), checklist=pb.checklist(listing, unresolved, attachments),
        attachments=attachments, risk_flags=risk_flags, claim_validation=issues,
        package_hash=pb.package_hash(str(listing.id), app.destination_domain, resume_text, cover, answers, attachments),
        status="ready_for_review", generation_notes=note)
    db.add(pkg)
    db.flush()
    app.package_id = pkg.id
    return pkg


def revise(db: Session, user: User, app: Application, *, cover_letter_text: str | None = None,
           resume_text: str | None = None, answers: list[dict[str, Any]] | None = None,
           instruction: str | None = None) -> ApplicationPackage:
    """Edit/revise the package — always invalidates any previous confirmation (JOB-016)."""
    if app.state in ("submitting", "submitted", "outcome_unknown", "archived"):
        raise PolicyViolation(f"Cannot revise an application that is {app.state}")
    pkg = current_package(db, app)
    listing = db.get(JobListing, app.job_listing_id)
    if pkg is None or listing is None:
        raise NotFoundError("Package not found")
    resume = db.get(ApplicationAsset, pkg.resume_asset_id) if pkg.resume_asset_id else None
    ev = pb.gather_evidence(db, user, resume)
    new_cover = pkg.cover_letter_text
    if instruction and any(w in instruction.lower() for w in ("concise", "shorter", "brief", "tighter")):
        new_cover, _ = pb.build_cover_letter(listing, ev, pkg.requirement_matrix_json, concise=True)
    if cover_letter_text is not None:
        new_cover = cover_letter_text[:20000]
    new_resume = resume_text[:40000] if resume_text is not None else pkg.resume_text
    new_answers = [dict(a) for a in pkg.answers_json]
    if answers:
        by_q = {a["question"]: a for a in new_answers}
        for edit in answers:
            q = str(edit.get("question", ""))
            if q in by_q:
                by_q[q]["answer"] = str(edit.get("answer", ""))[:5000]
                by_q[q]["status"] = "user_provided" if by_q[q]["answer"].strip() else "needs_user_value"
    invalidated = invalidate_confirmations(db, app, "package edited")
    if app.state != "preparing":
        transition(app, "preparing")
    new_pkg = _save_revision(db, user, listing, app, resume, new_resume, new_cover, new_answers,
                             pkg.requirement_matrix_json, pkg.attachments, [], ev, note=instruction)
    transition(app, "ready_for_review")
    event(db, app, "package_revised", revision=new_pkg.revision, confirmations_invalidated=invalidated)
    db.commit()
    return new_pkg


def invalidate_for_asset(db: Session, user: User, asset: ApplicationAsset) -> int:
    n = 0
    for pkg in db.scalars(select(ApplicationPackage).where(ApplicationPackage.user_id == user.id,
                                                           ApplicationPackage.status == "ready_for_review")).all():
        if any(a.get("asset_id") == str(asset.id) for a in pkg.attachments or []):
            pkg.attachments = [a for a in pkg.attachments if a.get("asset_id") != str(asset.id)]
            app = db.scalar(select(Application).where(Application.package_id == pkg.id))
            if app:
                invalidate_confirmations(db, app, "attachment deleted")
                pkg.package_hash = pb.package_hash(str(pkg.job_listing_id), app.destination_domain, pkg.resume_text,
                                                   pkg.cover_letter_text, pkg.answers_json, pkg.attachments)
            n += 1
    return n


# ------------------------------------------------------------------ confirmation -----------------
def _blocking_items(pkg: ApplicationPackage) -> list[str]:
    missing = [a["question"] for a in pkg.answers_json if a.get("required") and not str(a.get("answer", "")).strip()]
    placeholders = "[NEEDS YOUR INPUT" in (pkg.resume_text + pkg.cover_letter_text)
    out = [f"Unanswered: {q}" for q in missing]
    if placeholders:
        out.append("Replace every [NEEDS YOUR INPUT: …] placeholder in the CV and cover letter")
    if any(i.get("severity") == "high" for i in pkg.claim_validation or []):
        out.append("Resolve claims that aren't backed by your CV or verified facts")
    return out


def _warnings(listing: JobListing, app: Application, *, email: bool = False) -> list[dict[str, str]]:
    warns = [{"code": f["code"], "detail": f["detail"]} for f in listing.risk_flags or []
             if f.get("code") in ("lookalike_domain", "domain_mismatch", "url_shortener", "contains_instructions",
                                  "eligibility_unclear", "stale_listing") or f.get("severity") == "high"]
    listing_dom = domain_of(listing.canonical_url)
    if app.destination_domain and listing_dom and app.destination_domain != listing_dom and \
            not any(w["code"] in ("lookalike_domain", "domain_mismatch") for w in warns):
        warns.append({"code": "destination_differs_from_listing",
                      "detail": f"You'll submit on {app.destination_domain}, the listing is on {listing_dom}"})
    if email and app.recipient_email:
        from app.applications.recipient import _signals

        in_text = app.recipient_source in ("extracted", "source_field")
        warns = [w for w in warns if w["code"] != "destination_differs_from_listing"]
        warns += [{"code": f"recipient_{sig['code']}", "detail": sig["detail"]}
                  for sig in _signals(listing, app.recipient_email, in_text) if sig["severity"] != "info"]
    return warns


def request_confirmation(db: Session, user: User, app: Application) -> dict[str, Any]:
    """Return the complete final package + a confirmation challenge bound to it (JOB-018, MOB-003)."""
    if _prefs(db, user).submissions_paused:
        raise PolicyViolation("Application submissions are paused", code="submissions_paused")
    if app.state not in ("ready_for_review", "confirmed_for_submission"):
        raise PolicyViolation(f"Application must be ready for review (is '{app.state}')", code="not_ready")
    pkg = current_package(db, app)
    listing = db.get(JobListing, app.job_listing_id)
    if pkg is None or listing is None:
        raise NotFoundError("Package not found")
    if listing.listing_status != "open":
        raise PolicyViolation(f"Listing is {listing.listing_status}", code="listing_not_open")
    blocking = _blocking_items(pkg)
    if blocking:
        raise PolicyViolation("The package is not complete yet", code="package_incomplete",
                              details={"blocking_items": blocking})
    from app.applications import email_submission as es
    from app.applications.cv_style_store import user_style

    cv_style = user_style(db, user.id)  # frozen on the confirmation (CVD-008)
    email_route, email_unavailable = es.route(db, user, app, listing)
    email_draft = es.draft(db, user, app, listing, pkg, email_route, style=cv_style) if email_route else None
    if email_route:
        es.check_limits(db, user, app)
    # Email goes to the recipient's domain; otherwise the destination is the official application page.
    destination = email_route.recipient.rpartition("@")[2] if email_route else app.destination_domain
    if not destination:
        raise PolicyViolation("No verified destination for this application", code="no_destination")
    invalidate_confirmations(db, app, "superseded by a new confirmation request")
    challenge = secrets.token_urlsafe(24)
    ttl = get_settings().job_confirmation_ttl_minutes
    conf = ApplicationConfirmation(
        user_id=user.id, application_id=app.id, job_listing_id=listing.id, package_id=pkg.id,
        package_revision=pkg.revision, package_hash=pkg.package_hash,
        attachments_hash=pb.attachments_hash(pkg.attachments or []), destination_domain=destination,
        challenge_hash=hash_token(challenge), expires_at=datetime.now(UTC) + timedelta(minutes=ttl),
        email_binding_hash=es.binding_hash(email_route, email_draft) if email_route and email_draft else None,
        mail_account_id=email_route.account.id if email_route else None, cv_style_snapshot=cv_style)
    db.add(conf)
    db.flush()
    connector = connector_for_destination(app.destination_domain)
    mode = "email" if email_route else "connector" if connector.automated else "manual_handoff"
    event(db, app, "confirmation_requested", revision=pkg.revision, expires_minutes=ttl, mode=mode)
    db.commit()
    from app.applications.assets import download_token

    attachments = []
    for a in pkg.attachments or []:
        asset = db.get(ApplicationAsset, uuid.UUID(a["asset_id"]))
        attachments.append({**a, "download_token": download_token(asset) if asset and not asset.deleted_at else None})
    return {
        "confirmation_id": str(conf.id), "challenge": challenge, "expires_at": conf.expires_at.isoformat(),
        "job_id": str(listing.id), "job_ref": f"J-{listing.ref_number}", "employer": listing.employer_name,
        "role": listing.title, "location_eligibility": {"status": listing.eligibility_status,
                                                        "employer_wording": listing.eligibility_text},
        "destination_url": app.destination_url, "destination_domain": destination,
        "submission_mode": mode,
        "email": es.summary(email_draft, email_route) if email_route and email_draft else None,
        "email_unavailable_reason": email_unavailable,
        "package_revision": pkg.revision, "package_hash": pkg.package_hash,
        "attachments_hash": conf.attachments_hash, "resume_text": pkg.resume_text,
        "cover_letter_text": pkg.cover_letter_text, "answers": pkg.answers_json,
        "declarations": [a for a in pkg.answers_json if a.get("sensitive")], "attachments": attachments,
        "warnings": _warnings(listing, app, email=bool(email_route)),
        "notice": ("Confirming sends this email from your mailbox right away. It discloses your personal data to the "
                   "employer and is a real-world representation. Confirm only if every detail above is accurate."
                   if email_route else
                   "Submitting discloses your personal data to the employer and is a real-world representation. "
                   "Confirm only if every detail above is accurate."),
    }


def confirm_submit(db: Session, user: User, app: Application, *, confirmation_id: uuid.UUID, challenge: str,
                   job_id: uuid.UUID, package_hash: str, destination_domain: str, attachments_hash: str,
                   acknowledge_warnings: bool, actor: str = "user") -> dict[str, Any]:
    """Validate the explicit confirmation and route to a permitted connector or manual handoff."""
    if actor != "user":
        raise PolicyViolation("Only the authenticated user can confirm a submission", code="actor_not_user")
    now = datetime.now(UTC)

    def block(code: str, msg: str) -> PolicyViolation:
        event(db, app, "confirmation_rejected", reason=code)
        db.commit()
        return PolicyViolation(msg, code=code)

    if _prefs(db, user).submissions_paused:
        raise block("submissions_paused", "Application submissions are paused")
    conf = db.get(ApplicationConfirmation, confirmation_id)
    if conf is None or conf.user_id != user.id or conf.application_id != app.id:
        raise block("confirmation_not_found", "Confirmation not found for this application")
    if conf.used:
        raise block("confirmation_used", "This confirmation was already used")
    if conf.invalidated_at:
        raise block("confirmation_invalidated", f"Confirmation is no longer valid: {conf.invalidation_reason}")
    if conf.expires_at < now:
        raise block("confirmation_expired", "Confirmation expired — request a new one and review again")
    if hash_token(challenge) != conf.challenge_hash:
        raise block("challenge_mismatch", "Confirmation challenge does not match")
    if job_id != app.job_listing_id or job_id != conf.job_listing_id:
        raise block("wrong_job", "Confirmation is for a different job")
    pkg = current_package(db, app)
    if pkg is None or pkg.id != conf.package_id or pkg.package_hash != conf.package_hash or package_hash != pkg.package_hash:
        raise block("package_changed", "The package changed after it was presented — review it again")
    if destination_domain != conf.destination_domain or (
            not conf.email_binding_hash and destination_domain != app.destination_domain):
        raise block("destination_changed", "Destination domain does not match the reviewed destination")
    if attachments_hash != conf.attachments_hash or pb.attachments_hash(pkg.attachments or []) != conf.attachments_hash:
        raise block("attachments_changed", "Attachments changed after review")
    listing = db.get(JobListing, app.job_listing_id)
    assert listing is not None
    if listing.listing_status != "open":
        raise block("listing_not_open", f"Listing is now {listing.listing_status}")
    if _blocking_items(pkg):
        raise block("package_incomplete", "The package still has unresolved required items")
    from app.applications import email_submission as es

    email_route = None
    if conf.email_binding_hash:
        email_route, unavailable = es.route(db, user, app, listing)
        if email_route is None:
            raise block("email_unavailable", unavailable or "Sending by email is no longer available")
        if email_route.account.id != conf.mail_account_id or es.binding_hash(
                email_route, es.draft(db, user, app, listing, pkg, email_route)) != conf.email_binding_hash:
            raise block("email_changed", "The email changed after it was presented — review it again")
        try:
            es.check_limits(db, user, app)
        except PolicyViolation as exc:
            raise block(exc.code, exc.message) from exc
    warnings = _warnings(listing, app, email=email_route is not None)
    if warnings and not acknowledge_warnings:
        raise block("warnings_not_acknowledged", "Review and acknowledge the destination warnings first")
    conf.used, conf.confirmed_at = True, now
    transition(app, "confirmed_for_submission")
    app.confirmation_id = conf.id
    app.idempotency_key = app.idempotency_key or f"app_{app.id.hex}_{pkg.revision}"
    event(db, app, "submission_confirmed", revision=pkg.revision, destination=destination_domain)
    if email_route is not None:
        app.submission_mode = "email"
        app.required_user_action = None
        db.commit()
        from app.workers.tasks import send_application_email_task

        send_application_email_task.delay(str(app.id))
        return {"state": app.state, "submission_mode": "email", "destination_domain": destination_domain,
                "message": f"Sending from {email_route.account.email_address} to {email_route.recipient}…"}
    connector = connector_for_destination(app.destination_domain)
    if not connector.automated:
        transition(app, "needs_user_action")
        app.submission_mode = "manual_handoff"
        app.required_user_action = ("Open the official application page, submit the reviewed package yourself, "
                                    "then mark it as submitted here.")
        event(db, app, "manual_handoff", destination=destination_domain)
        db.commit()
        return {"state": app.state, "submission_mode": "manual_handoff", "handoff_url": app.destination_url,
                "destination_domain": app.destination_domain,
                "message": "Automated submission isn't supported for this destination. Open the official page to "
                           "submit; RolePilot did not submit anything."}
    app.submission_mode = "connector"
    db.commit()
    from app.workers.tasks import submit_application_task

    submit_application_task.delay(str(app.id))
    return {"state": app.state, "submission_mode": "connector", "message": "Submission queued"}


def execute_submission(db: Session, app_id: uuid.UUID) -> Application:
    """Worker step. Re-validates everything after confirmation (§B.6) and never submits without a
    used, user-issued confirmation bound to the current package."""
    app = db.get(Application, app_id)
    if app is None:
        raise NotFoundError("Application not found")
    user = db.get(User, app.user_id)
    assert user is not None
    if app.state != "confirmed_for_submission":
        return app
    conf = db.get(ApplicationConfirmation, app.confirmation_id) if app.confirmation_id else None
    pkg = current_package(db, app)
    listing = db.get(JobListing, app.job_listing_id)
    problems = []
    if conf is None or not conf.used or conf.confirmed_at is None or conf.invalidated_at:
        problems.append("no valid user confirmation")
    if conf and pkg and (conf.package_hash != pkg.package_hash or conf.package_id != pkg.id):
        problems.append("package changed after confirmation")
    if conf and conf.destination_domain != app.destination_domain:
        problems.append("destination changed")
    if listing is None or listing.listing_status != "open":
        problems.append("listing no longer open")
    if _prefs(db, user).submissions_paused:
        problems.append("submissions paused")
    if problems:
        invalidate_confirmations(db, app, "; ".join(problems))
        event(db, app, "submission_blocked", actor="worker", reasons=problems)
        db.commit()
        return app
    assert pkg is not None and listing is not None
    connector = connector_for_destination(app.destination_domain)
    if not connector.automated:
        transition(app, "needs_user_action")
        app.required_user_action = "Submit manually on the official page"
        db.commit()
        return app
    transition(app, "submitting")
    db.commit()
    try:
        result = connector.submit(idempotency_key=app.idempotency_key or "", destination_domain=app.destination_domain
                                  or "", package={"revision": pkg.revision, "hash": pkg.package_hash})
    except SubmissionError as exc:
        if exc.kind == "timeout":
            transition(app, "outcome_unknown")
            app.outcome_status = "unknown"
            app.last_error_code, app.last_error_message = "timeout", exc.message
            event(db, app, "outcome_unknown", actor="worker")
        else:
            transition(app, "needs_user_action")
            app.required_user_action = {
                "captcha": "The site requires a CAPTCHA — RolePilot never solves CAPTCHAs. Continue manually.",
                "legal_attestation": "A legal declaration is required — review and complete it yourself.",
                "form_changed": "The application form changed — review and continue manually.",
                "missing_answer": "The form asks for information not in your package.",
            }.get(exc.kind, f"Submission needs your attention: {exc.message}")
            app.last_error_code, app.last_error_message = exc.kind, exc.message
            event(db, app, "needs_user_action", actor="worker", kind=exc.kind)
        notify(db, user.id, "application_outcome", f"Application J-{listing.ref_number} needs attention",
               app.required_user_action or "Outcome unknown — reconcile before any retry.",
               dedup_key=f"app_attention:{app.id}:{app.state}", resource_type="application", resource_id=app.id,
               severity="warning", deep_link=f"/applications/{app.id}")
        db.commit()
        return app
    if result.reliable:
        _mark_submitted(db, app, result.reference, "confirmed", "worker")
    else:
        transition(app, "outcome_unknown")
        app.outcome_status = "unknown"
    db.commit()
    return app


def _mark_submitted(db: Session, app: Application, reference: str | None, outcome: str, actor: str) -> None:
    transition(app, "submitted")
    app.external_application_id = reference
    app.submitted_at = datetime.now(UTC)
    app.outcome_status = outcome
    app.required_user_action = None
    app.follow_up_at = app.submitted_at + timedelta(days=7)
    db.add(JobReminder(user_id=app.user_id, application_id=app.id, reminder_type="follow_up",
                       scheduled_at=app.follow_up_at,
                       message="Follow-up check: you recorded this application as submitted"
                       if outcome == "user_reported" else "Follow-up check on your submitted application"))
    m = db.scalar(select(JobMatch).where(JobMatch.user_id == app.user_id, JobMatch.job_listing_id == app.job_listing_id))
    if m:
        m.status = "applied"
    event(db, app, "submitted", actor=actor, outcome=outcome, reference=reference)


def mark_submitted_manually(db: Session, user: User, app: Application, reference: str | None) -> Application:
    if app.state != "needs_user_action" or app.submission_mode != "manual_handoff":
        raise PolicyViolation("Only applications handed off for manual submission can be marked as submitted")
    if app.confirmation_id is None:
        raise PolicyViolation("This package was never confirmed", code="not_confirmed")
    _mark_submitted(db, app, truncate(reference or "", 255) or None, "user_reported", "user")
    db.commit()
    return app


def cancel(db: Session, user: User, app: Application) -> dict[str, Any]:
    if app.state == "submitted":
        return {"state": app.state, "cancelled": False, "message": "Already submitted — it can't be withdrawn here."}
    if app.state in ("submitting", "outcome_unknown"):
        event(db, app, "cancel_requested_in_flight")
        db.commit()
        return {"state": app.state, "cancelled": False,
                "message": "A submission is in flight or its outcome is unknown; it may not be cancellable. "
                           "We'll report the real outcome."}
    n = invalidate_confirmations(db, app, "cancelled by user")
    if "archived" in TRANSITIONS.get(app.state, set()):
        transition(app, "archived")
    event(db, app, "cancelled", confirmations_invalidated=n)
    db.commit()
    return {"state": app.state, "cancelled": True, "confirmations_invalidated": n}


def set_state(db: Session, user: User, app: Application, target: str) -> Application:
    if target not in ("rejected", "archived", "shortlisted"):
        raise ValidationFailed("Only rejected, archived or shortlisted can be set directly")
    invalidate_confirmations(db, app, f"moved to {target}")
    transition(app, target)
    event(db, app, f"state_{target}")
    db.commit()
    return app


def halt_submissions(db: Session, user: User) -> dict[str, Any]:
    queued = in_flight = 0
    for app in db.scalars(select(Application).where(Application.user_id == user.id)).all():
        if app.state == "confirmed_for_submission":
            invalidate_confirmations(db, app, "submissions paused")
            event(db, app, "halted_by_pause")
            queued += 1
        elif app.state in ("submitting", "outcome_unknown"):
            in_flight += 1
    return {"queued_submissions_cancelled": queued, "in_flight_not_cancellable": in_flight}


def reconcile(db: Session, user: User, app: Application) -> dict[str, Any]:
    """Check an uncertain outcome before any retry (§B.6)."""
    if app.state != "outcome_unknown":
        return {"state": app.state, "action": "none"}
    if app.submission_mode == "email":
        return {"state": app.state, "action": "check_sent_folder",
                "message": app.required_user_action or "Check your Sent folder, then tell RolePilot whether it was sent."}
    connector = connector_for_destination(app.destination_domain)
    status = connector.status(app.idempotency_key or "") if connector.automated else "unknown"
    if status == "submitted":
        _mark_submitted(db, app, None, "confirmed", "worker")
        result = "submitted"
    else:
        transition(app, "needs_user_action")
        app.required_user_action = ("We couldn't confirm whether the application went through. Check your email or "
                                    "the employer's portal before trying again.")
        result = "needs_user_action"
    event(db, app, "reconciled", result=result)
    db.commit()
    return {"state": app.state, "action": result}


def _schedule_deadline_reminder(db: Session, app: Application, listing: JobListing) -> None:
    if not listing.deadline_at:
        return
    when = listing.deadline_at - timedelta(days=3)
    if when <= datetime.now(UTC):
        when = datetime.now(UTC) + timedelta(minutes=5)
    exists = db.scalar(select(JobReminder.id).where(JobReminder.application_id == app.id,
                                                    JobReminder.reminder_type == "deadline"))
    if not exists:
        db.add(JobReminder(user_id=app.user_id, application_id=app.id, reminder_type="deadline", scheduled_at=when,
                           message=f"Deadline for J-{listing.ref_number} is {listing.deadline_at:%Y-%m-%d}. "
                                   "This is a reminder only — nothing has been submitted."))


def deliver_due_reminders(db: Session, now: datetime | None = None) -> int:
    now = now or datetime.now(UTC)
    n = 0
    for r in db.scalars(select(JobReminder).where(JobReminder.status == "pending",
                                                  JobReminder.scheduled_at <= now)).all():
        app = db.get(Application, r.application_id)
        if app is None or (r.reminder_type == "deadline" and app.state in ("submitted", "archived", "rejected")):
            r.status = "cancelled"
            continue
        notify(db, r.user_id, "deadline" if r.reminder_type == "deadline" else "application_outcome",
               "Application reminder", r.message, dedup_key=f"reminder:{r.id}", resource_type="application",
               resource_id=r.application_id, deep_link=f"/applications/{r.application_id}")
        r.status, r.delivered_at = "delivered", now
        n += 1
    db.commit()
    return n
