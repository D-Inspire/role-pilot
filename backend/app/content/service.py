"""Draft lifecycle: create, edit (revisions), regenerate, feedback, checks, auto-queue routing."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.content import generation, risk_checks
from app.content.platform_adapters import RULES, split_thread, x_weighted_length
from app.core import audit
from app.core.errors import NotFoundError, PolicyViolation, ValidationFailed
from app.core.text import content_hash
from app.knowledge.profile_service import approved_claims
from app.models.content import Draft, DraftRevision
from app.models.research import ResearchTopic
from app.models.system import FeedbackEvent
from app.models.user import User
from app.policy import approval_rules
from app.policy.state_machine import transition

PERSONAL_TYPES = ("demonstrated_skill", "stated_experience")


def draft_hash(hook: str, content: str, thread_parts: list[str], source_refs: list[dict[str, Any]]) -> str:
    """Material identity of a draft: text + thread + cited evidence (§11.3)."""
    return content_hash(hook, content, "\x1e".join(thread_parts or []),
                        ",".join(sorted(str(r.get("url", "")) for r in source_refs or [])))


def _previous_texts(db: Session, user: User, exclude_group: uuid.UUID | None) -> list[str]:
    q = select(Draft.hook, Draft.content).where(Draft.user_id == user.id).order_by(Draft.created_at.desc()).limit(50)
    if exclude_group:
        q = q.where(Draft.variant_group != exclude_group)
    return [f"{h}\n{c}" for h, c in db.execute(q).all()]


def apply_checks(db: Session, user: User, draft: Draft, topic: ResearchTopic | None) -> None:
    personal_subjects = {c.subject for c in approved_claims(db, user, PERSONAL_TYPES)}
    report = risk_checks.run_checks(
        platform=draft.platform, hook=draft.hook, content=draft.content, hashtags=draft.hashtags or [],
        thread_parts=draft.thread_parts or [], sources=draft.source_references or [],
        personal_subjects=personal_subjects, previous_texts=_previous_texts(db, user, draft.variant_group),
        tone=draft.tone, breaking_allowed=bool(topic and topic.is_breaking),
        uncertainty_flags=list((topic.uncertainty_flags if topic else []) or [])
        + [f for f in (topic.risk_flags if topic else []) or [] if f in ("sample_data_not_current_news",
                                                                          "sensitive_subject")],
    )
    draft.verification_results = report.as_results()
    draft.risk_flags = report.flags
    draft.risk_level = report.risk_level
    draft.verification_status = report.verification_status
    draft.approval_requirement = report.approval_requirement
    draft.last_validated_hash = draft.content_hash
    draft.last_validated_at = datetime.now(UTC)


def _record_revision(db: Session, draft: Draft, source: str, note: str | None) -> None:
    db.add(DraftRevision(draft_id=draft.id, revision_number=draft.revision_number, hook=draft.hook,
                         content=draft.content, thread_parts=draft.thread_parts or [],
                         content_hash=draft.content_hash, change_source=source, change_note=note))


def create_drafts(db: Session, user: User, topic_id: uuid.UUID, platforms: list[str], *, tone: str | None,
                  length: str | None, reading_level: str | None, audience: str | None, hook_variant: int = 0
                  ) -> list[Draft]:
    topic = db.get(ResearchTopic, topic_id)
    if topic is None or topic.user_id != user.id:
        raise NotFoundError("Topic not found")
    if topic.research_status in ("excluded", "rejected"):
        raise PolicyViolation(f"Topic is {topic.research_status}; drafts cannot be generated from it")
    platforms = list(dict.fromkeys(platforms))
    if not platforms or any(p not in RULES for p in platforms):
        raise ValidationFailed("platforms must be a non-empty subset of linkedin, facebook, x")
    claims = approved_claims(db, user)
    tone = tone or user.preferred_tone
    length = length or user.default_length
    reading_level = reading_level or user.reading_level
    audience = audience or user.target_audience or topic.target_audience
    group = uuid.uuid4()
    drafts: list[Draft] = []
    for i, platform in enumerate(platforms):
        gen = generation.llm_draft(db, user, topic, platform, claims, tone=tone, length=length,
                                   reading_level=reading_level, audience=audience, feedback=None) \
            or generation.template_draft(topic, platform, claims, tone=tone, length=length,
                                         reading_level=reading_level, audience=audience,
                                         hook_variant=hook_variant + i)  # FR-052: vary per platform
        drafts.append(_persist_generated(db, user, topic, gen, group, tone, length, reading_level, audience))
    if topic.research_status in ("candidate", "saved", "approved"):
        topic.research_status = "used"
    db.commit()
    return drafts


def _persist_generated(db: Session, user: User, topic: ResearchTopic, gen: generation.GeneratedDraft,
                       group: uuid.UUID, tone: str, length: str, reading_level: str, audience: str) -> Draft:
    sources = topic.source_references or []
    d = Draft(user_id=user.id, topic_id=topic.id, variant_group=group, platform=gen.platform, category=gen.category,
              angle=topic.angle, hook=gen.hook, content=gen.content, thread_parts=gen.thread_parts,
              hashtags=gen.hashtags, revision_number=1,
              content_hash=draft_hash(gen.hook, gen.content, gen.thread_parts, sources),
              source_references=sources, personal_references=gen.personal_references,
              generation_model=gen.model, prompt_version=gen.prompt_version, tone=tone, length=length,
              reading_level=reading_level, audience=audience, status="draft")
    db.add(d)
    db.flush()
    apply_checks(db, user, d, topic)
    _record_revision(db, d, "generated", None)
    route_after_validation(db, user, d)
    audit.record(db, user_id=user.id, event_type="draft.created", resource_type="draft", resource_id=d.id,
                 metadata={"platform": d.platform, "risk_level": d.risk_level, "model": d.generation_model,
                           "prompt_version": d.prompt_version})
    return d


def route_after_validation(db: Session, user: User, draft: Draft) -> None:
    """Every new/edited draft goes to review unless the auto-publish policy fully qualifies it."""
    from app.publishing.scheduler import try_auto_queue

    if not try_auto_queue(db, user, draft):
        if draft.status != "needs_review":
            transition(draft, "needs_review")


def update_draft(db: Session, user: User, draft: Draft, *, hook: str | None, content: str | None,
                 thread_parts: list[str] | None, hashtags: list[str] | None, note: str | None) -> Draft:
    if draft.status in ("published", "publishing"):
        raise PolicyViolation(f"A {draft.status} draft cannot be edited")
    new_hook = hook if hook is not None else draft.hook
    new_content = content if content is not None else draft.content
    if not new_content.strip():
        raise ValidationFailed("Content cannot be empty")
    new_thread = thread_parts if thread_parts is not None else draft.thread_parts
    if draft.platform == "x" and content is not None and thread_parts is None:
        full = f"{new_hook}\n{new_content}"
        new_thread = split_thread(full) if x_weighted_length(full) > 280 else []
    new_hash = draft_hash(new_hook, new_content, new_thread or [], draft.source_references or [])
    if hashtags is not None:
        draft.hashtags = hashtags[:RULES[draft.platform].max_hashtags]
    if new_hash == draft.content_hash:
        db.commit()
        return draft  # whitespace-only edits are not material
    draft.hook, draft.content, draft.thread_parts = new_hook, new_content, new_thread or []
    draft.revision_number += 1
    draft.content_hash = new_hash
    # FR-062: a material change invalidates any approval and cancels jobs relying on it.
    invalidated = approval_rules.invalidate(db, draft, f"edited to revision {draft.revision_number}")
    if draft.status in ("rejected", "cancelled", "failed"):
        transition(draft, "needs_review")
    topic = db.get(ResearchTopic, draft.topic_id) if draft.topic_id else None
    apply_checks(db, user, draft, topic)
    _record_revision(db, draft, "user_edit", note)
    if draft.status == "draft":
        route_after_validation(db, user, draft)
    elif draft.status != "needs_review":
        transition(draft, "needs_review")
    audit.record(db, user_id=user.id, event_type="draft.edited", resource_type="draft", resource_id=draft.id,
                 metadata={"revision": draft.revision_number, "approvals_invalidated": invalidated})
    db.commit()
    return draft


def regenerate(db: Session, user: User, draft: Draft, feedback: str | None, hook_variant: int | None) -> Draft:
    if draft.status in ("published", "publishing"):
        raise PolicyViolation(f"A {draft.status} draft cannot be regenerated")
    topic = db.get(ResearchTopic, draft.topic_id) if draft.topic_id else None
    if topic is None:
        raise ValidationFailed("Original topic no longer exists")
    claims = approved_claims(db, user)
    variant = hook_variant if hook_variant is not None else draft.revision_number
    gen = generation.llm_draft(db, user, topic, draft.platform, claims, tone=draft.tone, length=draft.length,
                               reading_level=draft.reading_level, audience=draft.audience, feedback=feedback) \
        or generation.template_draft(topic, draft.platform, claims, tone=draft.tone, length=draft.length,
                                     reading_level=draft.reading_level, audience=draft.audience,
                                     hook_variant=variant, feedback=feedback)
    if feedback:
        draft.feedback = [*(draft.feedback or []), {"at": datetime.now(UTC).isoformat(), "text": feedback[:1000]}]
    draft.hook, draft.content, draft.thread_parts, draft.hashtags = gen.hook, gen.content, gen.thread_parts, gen.hashtags
    draft.personal_references = gen.personal_references
    draft.generation_model, draft.prompt_version = gen.model, gen.prompt_version
    draft.revision_number += 1
    draft.content_hash = draft_hash(gen.hook, gen.content, gen.thread_parts, draft.source_references or [])
    approval_rules.invalidate(db, draft, "regenerated")
    if draft.status not in ("draft", "needs_review"):
        transition(draft, "needs_review")
    apply_checks(db, user, draft, topic)
    _record_revision(db, draft, "regenerated", feedback)
    if draft.status == "draft":
        route_after_validation(db, user, draft)
    audit.record(db, user_id=user.id, event_type="draft.regenerated", resource_type="draft", resource_id=draft.id,
                 metadata={"revision": draft.revision_number})
    db.commit()
    return draft


def add_feedback(db: Session, user: User, draft: Draft, rating: int | None, label: str | None,
                 comment: str | None) -> FeedbackEvent:
    if rating is not None and not 1 <= rating <= 5:
        raise ValidationFailed("rating must be between 1 and 5")
    ev = FeedbackEvent(user_id=user.id, resource_type="draft", resource_id=str(draft.id), rating=rating,
                       label=label, comment=(comment or "")[:2000] or None)
    db.add(ev)
    draft.feedback = [*(draft.feedback or []), {"at": datetime.now(UTC).isoformat(), "rating": rating,
                                                "label": label, "text": (comment or "")[:500]}]
    from app.analytics.learning import learn_from_feedback

    learn_from_feedback(db, user, draft, rating, label)
    db.commit()
    return ev


def submit_for_review(db: Session, user: User, draft: Draft) -> Draft:
    if draft.status not in ("draft", "rejected", "cancelled"):
        raise PolicyViolation(f"Draft is already '{draft.status}'")
    transition(draft, "needs_review")
    db.commit()
    return draft


def manual_copy(draft: Draft) -> dict[str, Any]:
    """FR-072 fallback: text ready to paste where automated publishing is unsupported."""
    parts = draft.thread_parts or [f"{draft.hook}\n\n{draft.content}".strip()]
    return {"platform": draft.platform, "revision": draft.revision_number, "parts": parts,
            "text": "\n\n---\n\n".join(parts),
            "instructions": "Copy the text into the platform's composer. After posting, mark it as published "
                            "manually and paste the post URL so history stays accurate."}
