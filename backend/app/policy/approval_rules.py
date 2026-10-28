"""Approvals bound to a specific draft revision + destination (FR-057, FR-061, FR-062, §11.3)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import audit
from app.core.errors import PolicyViolation, ValidationFailed
from app.models.content import Approval, Draft
from app.models.publishing import ConnectedAccount, PublishingJob
from app.models.user import User
from app.policy.publishing_rules import HARD_BLOCK_FLAGS, get_policy
from app.policy.state_machine import can_transition, transition

ACK_REQUIRED_FLAGS = {"sensitive_topic", "personal_experience", "uncertain_research", "unsupported_factual_claim"}


def approve(db: Session, user: User, draft: Draft, revision: int, connected_account_id: uuid.UUID | None,
            reason: str | None, acknowledge_risks: bool) -> Approval:
    if revision != draft.revision_number:
        raise PolicyViolation("Approval must target the current revision", code="stale_revision",
                              details={"current_revision": draft.revision_number})
    if draft.status not in ("draft", "needs_review", "failed", "approved"):
        raise PolicyViolation(f"Drafts in '{draft.status}' cannot be approved")
    blocking = set(draft.risk_flags or []) & HARD_BLOCK_FLAGS
    if blocking:
        raise PolicyViolation("Draft is blocked until these issues are fixed: " + ", ".join(sorted(blocking)),
                              code="draft_blocked", details={"flags": sorted(blocking)})
    needs_ack = set(draft.risk_flags or []) & ACK_REQUIRED_FLAGS or draft.risk_level == "high"
    if needs_ack and not acknowledge_risks:
        raise PolicyViolation("This draft has risk flags; review them and set acknowledge_risks=true to approve",
                              code="risk_acknowledgement_required",
                              details={"flags": sorted(set(draft.risk_flags or [])), "risk_level": draft.risk_level})
    if connected_account_id:
        account = db.get(ConnectedAccount, connected_account_id)
        if account is None or account.user_id != user.id or account.platform != draft.platform:
            raise ValidationFailed("Destination account does not match this draft's platform")
    invalidate(db, draft, "superseded by new approval", keep_status=True)
    policy = get_policy(db, user)
    appr = Approval(draft_id=draft.id, reviewer_id=user.id, decision="approved", reason=reason,
                    approved_revision=draft.revision_number, approved_content_hash=draft.content_hash,
                    platform=draft.platform, connected_account_id=connected_account_id,
                    policy_version=policy.policy_version)
    db.add(appr)
    if draft.status != "approved":
        transition(draft, "approved")
    db.flush()
    audit.record(db, user_id=user.id, event_type="draft.approved", resource_type="draft", resource_id=draft.id,
                 metadata={"revision": draft.revision_number, "platform": draft.platform,
                           "account": str(connected_account_id) if connected_account_id else None,
                           "risk_level": draft.risk_level, "acknowledged": acknowledge_risks})
    return appr


def auto_approve(db: Session, user: User, draft: Draft, account: ConnectedAccount) -> Approval:
    policy = get_policy(db, user)
    appr = Approval(draft_id=draft.id, reviewer_id=None, decision="auto_approved",
                    reason="Qualified under automatic publishing policy", approved_revision=draft.revision_number,
                    approved_content_hash=draft.content_hash, platform=draft.platform,
                    connected_account_id=account.id, policy_version=policy.policy_version)
    db.add(appr)
    db.flush()
    audit.record(db, user_id=user.id, event_type="draft.auto_approved", resource_type="draft", resource_id=draft.id,
                 actor_type="policy", metadata={"revision": draft.revision_number, "account": str(account.id)})
    return appr


def reject(db: Session, user: User, draft: Draft, reason: str | None) -> Approval:
    if draft.status in ("published", "publishing"):
        raise PolicyViolation(f"Cannot reject a draft that is {draft.status}")
    invalidate(db, draft, "draft rejected", keep_status=True)
    appr = Approval(draft_id=draft.id, reviewer_id=user.id, decision="rejected", reason=reason,
                    approved_revision=draft.revision_number, approved_content_hash=draft.content_hash,
                    platform=draft.platform)
    db.add(appr)
    transition(draft, "rejected")
    audit.record(db, user_id=user.id, event_type="draft.rejected", resource_type="draft", resource_id=draft.id,
                 metadata={"reason": (reason or "")[:200]})
    return appr


def invalidate(db: Session, draft: Draft, reason: str, keep_status: bool = False) -> int:
    """Invalidate every active approval for the draft and cancel queued jobs relying on them."""
    now = datetime.now(UTC)
    count = 0
    for appr in db.scalars(select(Approval).where(Approval.draft_id == draft.id,
                                                  Approval.decision != "rejected",
                                                  Approval.invalidated_at.is_(None))).all():
        appr.invalidated_at = now
        appr.invalidation_reason = reason
        count += 1
    for job in db.scalars(select(PublishingJob).where(PublishingJob.draft_id == draft.id,
                                                      PublishingJob.status.in_(("queued", "scheduled")))).all():
        job.status = "cancelled"
        job.last_error_code = "approval_invalidated"
        job.last_error_message = reason
    if count and not keep_status and draft.status in ("approved", "scheduled") and \
            can_transition(draft.status, "needs_review"):
        draft.status = "needs_review"
        draft.scheduled_at = None
    return count


def valid_approval(db: Session, draft: Draft, account: ConnectedAccount | None) -> Approval | None:
    """Return the approval that authorises publishing this exact revision to this destination."""
    policy = None
    for appr in db.scalars(select(Approval).where(Approval.draft_id == draft.id,
                                                  Approval.decision.in_(("approved", "auto_approved")),
                                                  Approval.invalidated_at.is_(None))
                           .order_by(Approval.created_at.desc())).all():
        if appr.approved_revision != draft.revision_number or appr.approved_content_hash != draft.content_hash:
            continue
        if appr.platform != draft.platform:
            continue
        if appr.connected_account_id and (account is None or appr.connected_account_id != account.id):
            continue
        if appr.decision == "auto_approved":
            if policy is None:
                user = db.get(User, draft.user_id)
                assert user is not None
                policy = get_policy(db, user)
            if appr.policy_version != policy.policy_version:
                continue  # policy changed → auto approval must be re-evaluated
        return appr
    return None
