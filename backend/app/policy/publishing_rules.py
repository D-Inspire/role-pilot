"""Publishing policy: modes, pauses, windows, auto-publish eligibility (FR-057 … FR-064, §11).

This module is the single authority for whether something may publish. Clients only display
its results; model output can never set eligibility.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.content import Draft, PublishingPolicy
from app.models.publishing import ConnectedAccount, PublishingJob
from app.models.user import User

WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
RISK_ORDER = {"low": 0, "medium": 1, "high": 2}
HARD_BLOCK_FLAGS = {"unsupported_personal_claim", "privacy_exposure", "unsupported_breaking_label"}


def get_policy(db: Session, user: User) -> PublishingPolicy:
    policy = db.scalar(select(PublishingPolicy).where(PublishingPolicy.user_id == user.id))
    if policy is None:
        policy = PublishingPolicy(user_id=user.id)  # defaults: manual mode, auto-publish OFF
        db.add(policy)
        db.flush()
    return policy


def platform_enabled_by_config(platform: str, own_app: bool = False) -> bool:
    """Operator flags gate the shared app; a live account connected through the user's own developer app is that
    user's own authorization, so it isn't blocked by the operator's flag."""
    s = get_settings()
    return own_app or {"linkedin": s.linkedin_enabled, "facebook": s.facebook_enabled, "x": s.x_enabled}.get(
        platform, False) or s.integrations_mode == "sandbox"


def pause_reason(db: Session, user: User, platform: str) -> str | None:
    policy = get_policy(db, user)
    if policy.publishing_paused:
        return "All publishing is paused (emergency pause)"
    if platform in (policy.paused_platforms or []):
        return f"Publishing to {platform} is paused"
    integ = (user.integration_settings or {}).get(platform, {})
    if integ.get("enabled") is False:
        return f"The {platform} integration is disabled in settings"
    if integ.get("paused"):
        return f"The {platform} integration is paused in settings"
    return None


def account_problem(account: ConnectedAccount | None) -> str | None:
    if account is None:
        return "No connected destination account"
    if account.authorization_status != "connected":
        return f"Account authorization status is '{account.authorization_status}'"
    if account.status != "enabled":
        return f"Account is {account.status}"
    if account.token_expires_at and account.token_expires_at <= datetime.now(UTC):
        return "Account token has expired — reconnect the account"
    return None


def within_window(windows: list[dict[str, Any]], excluded_days: list[str], tz: str, now: datetime) -> bool:
    local = now.astimezone(ZoneInfo(tz or "UTC"))
    if WEEKDAYS[local.weekday()] in {d.lower() for d in excluded_days or []}:
        return False
    if not windows:
        return True
    hm = local.strftime("%H:%M")
    for w in windows:
        days = {d.lower() for d in w.get("days", [])}
        if days and WEEKDAYS[local.weekday()] not in days:
            continue
        if w.get("start", "00:00") <= hm < w.get("end", "23:59"):
            return True
    return False


@dataclass
class Eligibility:
    eligible: bool
    reasons: list[str] = field(default_factory=list)
    checks: dict[str, bool] = field(default_factory=dict)


def auto_publish_eligibility(db: Session, user: User, draft: Draft, account: ConnectedAccount | None,
                             now: datetime | None = None) -> Eligibility:
    """§11.2 — ALL conditions must hold."""
    now = now or datetime.now(UTC)
    policy = get_policy(db, user)
    pillar_ok = True
    if policy.auto_pillars:
        from app.models.research import ResearchTopic

        topic = db.get(ResearchTopic, draft.topic_id) if draft.topic_id else None
        pillar_ok = bool(topic and topic.content_pillar in policy.auto_pillars)
    if policy.mode == "hybrid":
        category_ok = draft.category in set(policy.auto_categories or []) | set(policy.routine_categories or [])
    else:
        category_ok = draft.category in (policy.auto_categories or [])
    already_published = db.scalar(select(PublishingJob.id).where(
        PublishingJob.draft_id == draft.id, PublishingJob.status == "published")) is not None
    windows = policy.auto_windows or user.publishing_windows or []
    checks = {
        "auto_publishing_enabled": policy.auto_publish_enabled and policy.mode in ("conditional", "hybrid"),
        "not_paused": pause_reason(db, user, draft.platform) is None,
        "destination_authorized": account_problem(account) is None and (account is None or
                                                                         account.platform == draft.platform),
        "platform_enabled_for_auto": draft.platform in (policy.auto_platforms or []),
        "category_enabled_for_auto": category_ok and pillar_ok,
        "passes_quality_checks": draft.verification_status == "passed",
        "no_mandatory_approval_rule": draft.approval_requirement == "auto_eligible",
        "no_unresolved_high_risk": RISK_ORDER.get(draft.risk_level, 2) <= RISK_ORDER.get(policy.max_auto_risk, 0)
        and not (set(draft.risk_flags or []) & HARD_BLOCK_FLAGS),
        "not_already_published": not already_published,
        "within_publishing_window": within_window(windows, user.excluded_days or [], user.timezone, now),
        "content_unchanged_since_validation": draft.last_validated_hash == draft.content_hash,
    }
    reasons = [k for k, ok in checks.items() if not ok]
    return Eligibility(eligible=not reasons, reasons=reasons, checks=checks)


def policy_summary(db: Session, user: User) -> dict[str, Any]:
    p = get_policy(db, user)
    return {
        "mode": p.mode,
        "auto_publish_enabled": p.auto_publish_enabled,
        "publishing_paused": p.publishing_paused,
        "paused_platforms": p.paused_platforms,
        "auto_platforms": p.auto_platforms,
        "auto_categories": p.auto_categories,
        "routine_categories": p.routine_categories,
        "auto_pillars": p.auto_pillars,
        "auto_windows": p.auto_windows,
        "max_auto_risk": p.max_auto_risk,
        "policy_version": p.policy_version,
    }


def bump_policy_version(policy: PublishingPolicy) -> None:
    policy.policy_version = (policy.policy_version or 1) + 1


def user_id_of(obj: Any) -> uuid.UUID:
    return obj.user_id
