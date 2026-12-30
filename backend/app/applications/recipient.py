"""Choosing who an application will be emailed to (MAIL-002…004). Nothing here sends anything.

Changing the recipient is a material change: any pending confirmation is invalidated (JOB-016), exactly like an
edit to the CV or cover letter.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.applications.policy import event, invalidate_confirmations
from app.core.errors import PolicyViolation
from app.jobs.normalization import domain_of
from app.mail import recipients as rx
from app.models.applications import Application
from app.models.jobs import JobListing
from app.models.user import User

LOCKED_STATES = ("submitting", "submitted", "outcome_unknown", "archived")


def _signals(listing: JobListing, email: str, in_text: bool) -> list[dict[str, Any]]:
    return [vars(s) for s in rx.signals(email, employer_name=listing.employer_name,
                                        employer_domain=listing.employer_domain,
                                        other_domains=[listing.application_domain, domain_of(listing.canonical_url)],
                                        listing_risk=listing.risk_level, in_job_text=in_text)]


def candidates(listing: JobListing) -> list[rx.Candidate]:
    found = rx.find_candidates(listing.description_text, listing.apply_url)
    for c in found:
        c.signals = [rx.Signal(**s) for s in _signals(listing, c.email, True)]
    return found


def info(db: Session, app: Application) -> dict[str, Any]:
    listing = db.get(JobListing, app.job_listing_id)
    assert listing is not None
    found = candidates(listing)
    current = app.recipient_email
    in_text = bool(current) and any(c.email.lower() == (current or "").lower() for c in found)
    return {
        "recipient_email": current, "recipient_source": app.recipient_source,
        "signals": _signals(listing, current, in_text) if current else [],
        "candidates": [c.to_dict() for c in found],
        "suggested": (best.email if (best := rx.best_candidate(found)) else None),
        "editable": app.state not in LOCKED_STATES,
    }


def set_subject(db: Session, user: User, app: Application, subject: str | None) -> None:
    from app.mail.compose import clean_subject

    if app.state in LOCKED_STATES:
        raise PolicyViolation(f"The email can't change once an application is {app.state}", code="recipient_locked")
    new = clean_subject(subject) if subject and subject.strip() else None
    if new != app.email_subject:
        invalidated = invalidate_confirmations(db, app, "subject changed")
        app.email_subject = new
        event(db, app, "email_subject_set" if new else "email_subject_reset", confirmations_invalidated=invalidated)
    db.commit()


def set_recipient(db: Session, user: User, app: Application, email: str | None) -> dict[str, Any]:
    if app.state in LOCKED_STATES:
        raise PolicyViolation(f"The recipient can't change once an application is {app.state}",
                              code="recipient_locked")
    listing = db.get(JobListing, app.job_listing_id)
    assert listing is not None
    if email is None or not email.strip():
        new, source = None, None
    else:
        new = rx.normalize(email)
        match = next((c for c in candidates(listing) if c.email.lower() == new.lower()), None)
        source = match.source if match else "user"
    if new != app.recipient_email:
        invalidated = invalidate_confirmations(db, app, "recipient changed")
        app.recipient_email, app.recipient_source = new, source
        # Only the domain is recorded — addresses are personal data (§13.2).
        event(db, app, "recipient_set" if new else "recipient_cleared",
              domain=new.rpartition("@")[2] if new else None, source=source, confirmations_invalidated=invalidated)
    db.commit()
    return info(db, app)
