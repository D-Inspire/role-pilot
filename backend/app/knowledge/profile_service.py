"""Professional profile: claims, user review, versioning, content pillars (FR-023 … FR-028)."""

from __future__ import annotations

import uuid
from collections import defaultdict
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import audit
from app.core.errors import ValidationFailed
from app.knowledge.extraction import extract_claims, validate_claim_integrity
from app.models.content import Draft
from app.models.imports import Conversation
from app.models.knowledge import ContentPillar, ProfileClaim, ProfileVersion
from app.models.research import ResearchTopic
from app.models.user import User

USER_DECIDED = ("user_approved", "user_corrected", "rejected")
PILLAR_TYPES = ("demonstrated_skill", "stated_experience", "emerging_interest")
TYPE_WEIGHT = {"demonstrated_skill": 1.0, "stated_experience": 0.8, "emerging_interest": 0.5}


def current_version(db: Session, user: User) -> int:
    return int(db.scalar(select(func.max(ProfileVersion.version)).where(ProfileVersion.user_id == user.id)) or 0)


def _snapshot(db: Session, user: User) -> dict[str, Any]:
    claims = db.scalars(select(ProfileClaim).where(ProfileClaim.user_id == user.id,
                                                   ProfileClaim.is_active.is_(True))).all()
    pillars = db.scalars(select(ContentPillar).where(ContentPillar.user_id == user.id)).all()
    return {
        "claims": [{"id": str(c.id), "type": c.claim_type, "subject": c.subject, "text": c.claim_text,
                    "confidence": c.confidence, "status": c.verification_status,
                    "evidence_count": len(c.evidence_references or [])} for c in claims],
        "pillars": [{"id": str(p.id), "name": p.name, "status": p.status} for p in pillars],
    }


def _new_version(db: Session, user: User, change_type: str, summary: str) -> int:
    version = current_version(db, user) + 1
    db.flush()
    db.add(ProfileVersion(user_id=user.id, version=version, change_type=change_type, change_summary=summary,
                          snapshot=_snapshot(db, user)))
    return version


def analyze_profile(db: Session, user: User) -> dict[str, Any]:
    included = db.scalar(select(func.count()).select_from(Conversation).where(
        Conversation.user_id == user.id, Conversation.privacy_status == "included")) or 0
    if not included:
        raise ValidationFailed("There are no conversations to learn from yet. Import your ChatGPT or Claude export first, "
                               "and make sure at least one conversation is included in analysis.",
                               code="no_included_conversations")
    drafts = extract_claims(db, user)
    existing = {
        (c.claim_type, c.subject): c
        for c in db.scalars(select(ProfileClaim).where(ProfileClaim.user_id == user.id)).all()
    }
    version = current_version(db, user) + 1
    seen: set[tuple[str, str]] = set()
    added = updated = 0
    for d in drafts:
        if not validate_claim_integrity(d.claim_type, d.evidence, d.verification_status):
            d.verification_status = "hypothesis"  # never present unsupported claims as fact
        key = (d.claim_type, d.subject)
        seen.add(key)
        prev = existing.get(key)
        if prev and prev.verification_status in USER_DECIDED:
            # Respect user decisions; refresh evidence only.
            prev.evidence_references = d.evidence
            prev.profile_version = version
            updated += 1
            continue
        if prev:
            prev.claim_text, prev.confidence = d.claim_text, d.confidence
            prev.evidence_references, prev.verification_status = d.evidence, d.verification_status
            prev.category, prev.is_active, prev.profile_version = d.category, True, version
            updated += 1
        else:
            db.add(ProfileClaim(user_id=user.id, claim_type=d.claim_type, subject=d.subject, category=d.category,
                                claim_text=d.claim_text, confidence=d.confidence, evidence_references=d.evidence,
                                verification_status=d.verification_status, profile_version=version))
            added += 1
    retired = 0
    for key, c in existing.items():
        if key not in seen and c.verification_status not in USER_DECIDED and c.is_active:
            c.is_active = False
            retired += 1
    db.flush()
    propose_pillars(db, user)
    summary = f"Analysis: {added} new, {updated} refreshed, {retired} retired claims"
    _new_version(db, user, "analysis", summary)
    audit.record(db, user_id=user.id, event_type="profile.analyzed", resource_type="profile",
                 metadata={"added": added, "updated": updated, "retired": retired, "version": version})
    onboarding = dict(user.onboarding_state or {})
    onboarding["profile_generated"] = True
    user.onboarding_state = onboarding
    db.commit()
    return get_profile(db, user)


def propose_pillars(db: Session, user: User) -> list[ContentPillar]:
    """Propose 3–5 content pillars from the approved/evidence-backed profile (FR-025)."""
    claims = db.scalars(select(ProfileClaim).where(
        ProfileClaim.user_id == user.id, ProfileClaim.is_active.is_(True),
        ProfileClaim.claim_type.in_(PILLAR_TYPES),
        ProfileClaim.verification_status.in_(("evidence_backed", "user_approved", "user_corrected")),
    )).all()
    by_cat: dict[str, list[ProfileClaim]] = defaultdict(list)
    for c in claims:
        by_cat[c.category].append(c)
    ranked = sorted(by_cat.items(), key=lambda kv: -sum(TYPE_WEIGHT[c.claim_type] * c.confidence for c in kv[1]))
    existing = {p.category: p for p in db.scalars(select(ContentPillar).where(ContentPillar.user_id == user.id))}
    result: list[ContentPillar] = []
    for rank, (cat, cs) in enumerate(ranked[:5]):
        subjects = list(dict.fromkeys(c.subject for c in sorted(cs, key=lambda c: -c.confidence)))[:5]
        has_expertise = any(c.claim_type != "emerging_interest" for c in cs)
        desc = (f"Practical insights on {', '.join(subjects)} grounded in your own work."
                if has_expertise else
                f"Learning-in-public notes on {', '.join(subjects)} (interest, not claimed expertise).")
        p = existing.get(cat)
        if p is None:
            p = ContentPillar(user_id=user.id, name=cat, category=cat, description=desc, subjects=subjects,
                              claim_ids=[str(c.id) for c in cs], status="proposed", rank=rank)
            db.add(p)
        elif p.status == "proposed":
            p.subjects, p.description, p.rank = subjects, desc, rank
            p.claim_ids = [str(c.id) for c in cs]
        else:
            p.claim_ids = [str(c.id) for c in cs]
        result.append(p)
    db.flush()
    return result


def update_claim(db: Session, user: User, claim: ProfileClaim, action: str, text: str | None,
                 feedback: str | None) -> ProfileClaim:
    if action == "approve":
        claim.verification_status = "user_approved"
        claim.is_active = True
    elif action == "reject":
        claim.verification_status = "rejected"
        claim.is_active = False
    elif action == "correct":
        if not text or not text.strip():
            raise ValidationFailed("Corrected claim text is required")
        claim.claim_text = text.strip()[:2000]
        claim.verification_status = "user_corrected"
        claim.is_active = True
    elif action == "remove":
        claim.is_active = False
        claim.verification_status = "rejected"
    else:
        raise ValidationFailed("action must be approve, reject, correct or remove")
    if feedback:
        claim.user_feedback = feedback[:2000]
    db.flush()
    version = _new_version(db, user, "user_edit", f"Claim '{claim.subject}' ({claim.claim_type}) → {action}")
    claim.profile_version = version
    audit.record(db, user_id=user.id, event_type="profile.claim_updated", resource_type="profile_claim",
                 resource_id=claim.id, metadata={"action": action})
    db.commit()
    return claim


def add_user_claim(db: Session, user: User, claim_type: str, subject: str, text: str) -> ProfileClaim:
    """A claim the user states directly. Stored as user-provided, never as AI-verified."""
    if claim_type not in ("stated_experience", "demonstrated_skill", "emerging_interest"):
        raise ValidationFailed("Unsupported claim type")
    from app.core.taxonomy import skill_by_name

    skill = skill_by_name(subject)
    claim = ProfileClaim(user_id=user.id, claim_type=claim_type, subject=subject[:120],
                         category=skill.category if skill else "General Technology", claim_text=text[:2000],
                         confidence=0.7, evidence_references=[{"signal": "user_provided"}],
                         verification_status="user_approved", profile_version=current_version(db, user) + 1)
    db.add(claim)
    db.flush()
    _new_version(db, user, "user_edit", f"User added claim '{subject}'")
    db.commit()
    return claim


def update_pillar(db: Session, user: User, pillar: ContentPillar, action: str, name: str | None,
                  description: str | None) -> ContentPillar:
    if action == "approve":
        pillar.status = "approved"
    elif action == "reject":
        pillar.status = "rejected"
    elif action != "edit":
        raise ValidationFailed("action must be approve, reject or edit")
    if name:
        pillar.name = name.strip()[:160]
    if description is not None:
        pillar.description = description.strip()[:2000]
    db.flush()
    _new_version(db, user, "user_edit", f"Pillar '{pillar.name}' → {action}")
    approved = db.scalar(select(func.count()).select_from(ContentPillar).where(
        ContentPillar.user_id == user.id, ContentPillar.status == "approved")) or 0
    onboarding = dict(user.onboarding_state or {})
    onboarding["pillars_approved"] = approved > 0
    user.onboarding_state = onboarding
    audit.record(db, user_id=user.id, event_type="profile.pillar_updated", resource_type="content_pillar",
                 resource_id=pillar.id, metadata={"action": action})
    db.commit()
    return pillar


def get_profile(db: Session, user: User) -> dict[str, Any]:
    claims = db.scalars(select(ProfileClaim).where(ProfileClaim.user_id == user.id)
                        .order_by(ProfileClaim.confidence.desc())).all()
    pillars = db.scalars(select(ContentPillar).where(ContentPillar.user_id == user.id)
                         .order_by(ContentPillar.rank)).all()
    versions = db.scalars(select(ProfileVersion).where(ProfileVersion.user_id == user.id)
                          .order_by(ProfileVersion.version.desc()).limit(20)).all()
    active = [c for c in claims if c.is_active]
    expertise = [c.subject for c in active if c.claim_type in ("demonstrated_skill", "stated_experience")
                 and c.verification_status != "rejected"]
    interests = [c.subject for c in active if c.claim_type == "emerging_interest"]
    summary = ""
    if expertise or interests:
        summary = (f"Evidence suggests hands-on work with {', '.join(dict.fromkeys(expertise[:6]))}"
                   if expertise else "No demonstrated expertise identified yet")
        if interests:
            summary += f"; currently exploring {', '.join(interests[:4])}"
        summary += ". Review and approve each claim below."
    return {
        "user": {"display_name": user.display_name, "professional_description": user.professional_description,
                 "target_audience": user.target_audience, "preferred_tone": user.preferred_tone},
        "summary": summary,
        "version": current_version(db, user),
        "claims": claims,
        "pillars": pillars,
        "versions": versions,
    }


def remove_evidence_for_messages(db: Session, user: User, message_ids: set[uuid.UUID]) -> int:
    """Remove derived knowledge that references deleted/excluded messages (FR-016)."""
    if not message_ids:
        return 0
    ids = {str(m) for m in message_ids}
    changed = 0
    for c in db.scalars(select(ProfileClaim).where(ProfileClaim.user_id == user.id)).all():
        refs = c.evidence_references or []
        kept = [r for r in refs if str(r.get("message_id")) not in ids]
        if len(kept) != len(refs):
            c.evidence_references = kept
            changed += 1
            if not kept and c.verification_status not in ("user_approved", "user_corrected"):
                c.is_active = False
                c.verification_status = "hypothesis"
    holders: list[ResearchTopic | Draft] = [
        *db.scalars(select(ResearchTopic).where(ResearchTopic.user_id == user.id)).all(),
        *db.scalars(select(Draft).where(Draft.user_id == user.id)).all(),
    ]
    for obj in holders:
        refs = obj.personal_references or []
        kept = [r for r in refs if str(r.get("message_id")) not in ids]
        if len(kept) != len(refs):
            obj.personal_references = kept
    db.flush()
    return changed


def approved_claims(db: Session, user: User, types: tuple[str, ...] = PILLAR_TYPES) -> list[ProfileClaim]:
    """Claims usable as personal context: evidence-backed or user-approved, active, not rejected."""
    return list(db.scalars(select(ProfileClaim).where(
        ProfileClaim.user_id == user.id, ProfileClaim.is_active.is_(True),
        ProfileClaim.claim_type.in_(types),
        ProfileClaim.verification_status.in_(("evidence_backed", "user_approved", "user_corrected")),
    )).all())
