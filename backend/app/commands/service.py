"""Command handling: parse → log → deterministic policy evaluation → (optional) execution.

``policy_result`` is always computed here from server state. A command can never submit an
application: ``confirm_submit`` only points the user to the bound confirmation flow.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.applications import policy as app_policy
from app.commands.parser import HIGH_IMPACT, ParsedCommand, parse
from app.core import audit
from app.core.errors import AppError, NotFoundError, ValidationFailed
from app.jobs import service as jobs
from app.models.applications import Application, ApplicationConfirmation
from app.models.jobs import JobListing, JobMatch
from app.models.system import CommandLog
from app.models.user import User


def _find_application(db: Session, user: User, ref: str | None) -> Application | None:
    if ref:
        listing = jobs.resolve_job_ref(db, user, ref)
        return db.scalar(select(Application).where(Application.user_id == user.id,
                                                   Application.job_listing_id == listing.id))
    ready = db.scalars(select(Application).where(Application.user_id == user.id,
                                                 Application.state == "ready_for_review")).all()
    return ready[0] if len(ready) == 1 else None


def evaluate(db: Session, user: User, cmd: ParsedCommand) -> dict[str, Any]:
    prefs = jobs.get_preferences(db, user)
    if cmd.clarification_question:
        return {"allowed": False, "reason": "clarification_needed"}
    if cmd.intent in ("find_jobs",):
        return {"allowed": not prefs.discovery_paused, "reason": "discovery_paused" if prefs.discovery_paused else "ok"}
    if cmd.intent == "prepare_application":
        if prefs.preparation_paused:
            return {"allowed": False, "reason": "preparation_paused"}
        return {"allowed": True, "reason": "ok", "note": "Prepares a package for review. Nothing will be submitted."}
    if cmd.intent == "request_submit":
        if prefs.submissions_paused:
            return {"allowed": False, "reason": "submissions_paused"}
        return {"allowed": True, "reason": "ok",
                "note": "Shows the full final package and issues a confirmation challenge. Submission still needs "
                        "your explicit confirmation on the review screen."}
    if cmd.intent == "confirm_submit":
        return {"allowed": False, "reason": "use_bound_confirmation",
                "note": "Submissions are only accepted through the review screen's Confirm control, bound to the "
                        "exact package you reviewed."}
    return {"allowed": True, "reason": "ok"}


def handle(db: Session, user: User, text: str) -> CommandLog:
    cmd = parse(text)
    policy_result = evaluate(db, user, cmd)
    log = CommandLog(user_id=user.id, raw_text=text[:500], parsed_intent=cmd.intent,
                     target_job_id=cmd.target_job_ref, proposed_action=cmd.proposed_action,
                     required_inputs=cmd.required_inputs,
                     confirmation_required=cmd.confirmation_required or cmd.intent in HIGH_IMPACT,
                     policy_result=policy_result, clarification_question=cmd.clarification_question,
                     confidence=cmd.confidence,
                     status="needs_clarification" if cmd.clarification_question else "proposed")
    if cmd.intent == "confirm_submit" and cmd.target_job_ref:
        try:
            app = _find_application(db, user, cmd.target_job_ref)
        except NotFoundError:
            app = None
        pending = None
        if app:
            pending = db.scalar(select(ApplicationConfirmation).where(
                ApplicationConfirmation.application_id == app.id, ApplicationConfirmation.used.is_(False),
                ApplicationConfirmation.invalidated_at.is_(None),
                ApplicationConfirmation.expires_at > datetime.now(UTC)))
        log.result = {"application_id": str(app.id) if app else None,
                      "pending_confirmation_id": str(pending.id) if pending else None,
                      "next_step": "Open the application review screen and press Confirm submission"
                      if pending else "Request a confirmation first (review the final package)"}
    db.add(log)
    audit.record(db, user_id=user.id, event_type="command.interpreted", resource_type="command",
                 metadata={"intent": cmd.intent, "confidence": cmd.confidence, "allowed": policy_result["allowed"]})
    db.commit()
    return log


def execute(db: Session, user: User, log: CommandLog) -> CommandLog:
    if log.status not in ("proposed",):
        raise ValidationFailed(f"Command is {log.status} and cannot be executed")
    cmd_intent = log.parsed_intent
    params = (log.proposed_action or {}).get("parameters", {})
    ref = log.target_job_id
    # Re-evaluate policy at execution time from current state (never trust the stored result).
    reparsed = parse(log.raw_text)
    policy_result = evaluate(db, user, reparsed)
    log.policy_result = policy_result
    if not policy_result["allowed"]:
        log.status = "rejected"
        db.commit()
        return log
    result: dict[str, Any]
    try:
        if cmd_intent == "find_jobs":
            result = jobs.run_now(db, user, params.get("terms") or None, trigger="command")
        elif cmd_intent == "show_jobs":
            result = {"jobs": show_jobs(db, user, params)}
        elif cmd_intent == "add_exclusions":
            prefs = jobs.get_preferences(db, user)
            updates: dict[str, Any] = {}
            if params.get("exclude_terms"):
                updates["exclude_terms"] = sorted(set(prefs.exclude_terms or []) | set(params["exclude_terms"]))
            if params.get("blocked_employers"):
                updates["blocked_employers"] = sorted(set(prefs.blocked_employers or [])
                                                      | set(params["blocked_employers"]))
            jobs.update_preferences(db, user, updates)
            result = {"updated": updates, "rescored": True}
        elif cmd_intent == "prepare_application":
            listing = jobs.resolve_job_ref(db, user, ref or "")
            prepared = app_policy.prepare(db, user, listing, actor="user")
            result = {"application_id": str(prepared.id), "state": prepared.state, "submitted": False}
        elif cmd_intent == "revise_package":
            app = _find_application(db, user, ref)
            if app is None:
                raise ValidationFailed("Which application? Include the job ID (e.g. J-123).")
            pkg = app_policy.revise(db, user, app, instruction=params.get("instruction"))
            result = {"application_id": str(app.id), "revision": pkg.revision, "confirmation_invalidated": True}
        elif cmd_intent == "request_submit":
            app = _find_application(db, user, ref)
            if app is None:
                raise ValidationFailed("Prepare an application for this job first.")
            summary = app_policy.request_confirmation(db, user, app)
            summary.pop("challenge", None)  # the challenge is only delivered to the review screen request
            result = {"application_id": str(app.id), "review_required": True,
                      "message": "Open the review screen to see the full package and confirm.", "summary": summary}
        elif cmd_intent == "pause_job_applications":
            result = jobs.pause(db, user, "submissions", True)
        elif cmd_intent == "pause_job_discovery":
            result = jobs.pause(db, user, "discovery", True)
        elif cmd_intent == "pause_publishing":
            from app.policy.publishing_rules import get_policy

            pol = get_policy(db, user)
            pol.publishing_paused = True
            audit.record(db, user_id=user.id, event_type="publishing.paused", resource_type="publishing_policy",
                         resource_id=pol.id, metadata={"via": "command"})
            db.commit()
            result = {"publishing_paused": True}
        elif cmd_intent in ("save_job", "dismiss_job"):
            listing = jobs.resolve_job_ref(db, user, ref or "")
            m = jobs.save_job(db, user, listing.id) if cmd_intent == "save_job" else \
                jobs.dismiss_job(db, user, listing.id, "via command")
            result = {"job_id": str(listing.id), "status": m.status}
        else:
            raise ValidationFailed("Nothing to execute for this command")
    except AppError as exc:
        db.rollback()
        log = db.get(CommandLog, log.id)  # type: ignore[assignment]
        assert log is not None
        log.status, log.result = "rejected", {"error": exc.code, "message": exc.message, "details": exc.details}
        db.commit()
        return log
    log.status, log.result, log.executed_at = "executed", result, datetime.now(UTC)
    audit.record(db, user_id=user.id, event_type="command.executed", resource_type="command", resource_id=log.id,
                 metadata={"intent": cmd_intent})
    db.commit()
    return log


def show_jobs(db: Session, user: User, params: dict[str, Any]) -> list[dict[str, Any]]:
    limit = max(1, min(int(params.get("limit", 10)), 50))
    eligible_for = set(params.get("eligible_for") or [])
    rows = db.execute(select(JobMatch, JobListing).join(JobListing, JobListing.id == JobMatch.job_listing_id)
                      .where(JobMatch.user_id == user.id, JobMatch.hard_excluded.is_(False),
                             JobMatch.status != "dismissed")
                      .order_by(JobMatch.score.desc(), JobListing.posted_at.desc(), JobListing.ref_number)).all()
    out: list[dict[str, Any]] = []
    from app.jobs.normalization import COUNTRY_REGIONS

    expanded: set[str] = set()
    for r in eligible_for:
        expanded |= COUNTRY_REGIONS.get(r.replace("_", " "), {r})
    for m, li in rows:
        skills = set(params.get("skills") or [])
        if skills and not skills & set((li.skills_required or []) + (li.skills_preferred or [])):
            continue
        status = "eligible"
        if eligible_for:
            if li.eligibility_status == "explicit_worldwide" or set(li.eligible_regions or []) & (expanded - {"worldwide"}):
                status = "eligible"
            elif li.eligibility_status == "unclear":
                status = "unclear — not assumed eligible"
            else:
                continue
        out.append({"job_id": str(li.id), "ref": f"J-{li.ref_number}", "title": li.title, "employer": li.employer_name,
                    "score": m.score, "eligibility": status, "employer_wording": li.eligibility_text})
        if len(out) >= limit:
            break
    return out


def get_log(db: Session, user: User, command_id: uuid.UUID) -> CommandLog:
    log = db.get(CommandLog, command_id)
    if log is None or log.user_id != user.id:
        raise NotFoundError("Command not found")
    return log
