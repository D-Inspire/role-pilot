"""Topic discovery across approved content pillars (FR-035 … FR-041, §9.2, §9.3)."""

from __future__ import annotations

import logging
import re
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analytics.learning import pillar_affinity
from app.core import audit
from app.core.errors import NotFoundError, ValidationFailed
from app.core.logging import log_event
from app.core.taxonomy import find_skills
from app.core.text import content_hash, detect_injection, fingerprint, jaccard, keyword_set, similarity
from app.knowledge.profile_service import approved_claims
from app.knowledge.retrieval import search as knowledge_search
from app.models.content import Draft
from app.models.knowledge import ContentPillar
from app.models.research import ResearchSource, ResearchTopic
from app.models.user import User
from app.research import scoring
from app.research.provider import ResearchProvider, SourceDocument, get_providers
from app.research.verification import SourceView, assess, extract_event_date, reliability_for_domain

logger = logging.getLogger(__name__)

SENSITIVE_SUBJECTS = re.compile(
    r"\b(election|politic|religio|abortion|war\b|layoffs?|lawsuit|medical advice|diagnos|investment advice|"
    r"crypto(currency)? price|stock tip|immigration)\w*", re.IGNORECASE)

ANGLE_TYPES = (
    "practical_implications", "technical_demonstration", "documented_personal_lesson", "comparison_of_approaches",
    "analysis_of_real_problem", "reasoned_question",
)


def _store_sources(db: Session, user: User, docs: list[SourceDocument]) -> list[ResearchSource]:
    stored: list[ResearchSource] = []
    for d in docs:
        existing = db.scalar(select(ResearchSource).where(ResearchSource.user_id == user.id,
                                                          ResearchSource.url == d.url[:2048]))
        injection = bool(detect_injection(d.title + " " + d.snippet))
        reliability = d.reliability_hint if (d.provider == "fixture" and d.reliability_hint) else \
            reliability_for_domain(d.domain)
        if existing:
            existing.retrieved_at = datetime.now(UTC)
            existing.discussion_signal = max(existing.discussion_signal, d.discussion_signal)
            stored.append(existing)
            continue
        src = ResearchSource(
            user_id=user.id, url=d.url[:2048], domain=d.domain, title=d.title[:500], publisher=d.publisher,
            published_at=d.published_at, event_date=extract_event_date(d.snippet), excerpt=d.snippet,
            provider=d.provider, reliability=reliability, injection_suspected=injection,
            discussion_signal=d.discussion_signal, content_hash=content_hash(d.title, d.snippet),
        )
        db.add(src)
        stored.append(src)
    db.flush()
    return stored


def _cluster(sources: list[ResearchSource], threshold: float = 0.3) -> list[list[ResearchSource]]:
    clusters: list[list[ResearchSource]] = []
    for s in sources:
        kw = keyword_set(s.title + " " + s.excerpt[:300])
        for c in clusters:
            if jaccard(kw, keyword_set(c[0].title + " " + c[0].excerpt[:300])) >= threshold:
                if s.url not in {x.url for x in c}:
                    c.append(s)
                break
        else:
            clusters.append([s])
    return clusters


def _choose_angle(title: str, text: str, has_personal: bool, subject: str, audience: str,
                  exclude_types: set[str]) -> tuple[str, str, str]:
    t = (title + " " + text).lower()
    candidates: list[str] = []
    if has_personal:
        candidates.append("documented_personal_lesson")
    if re.search(r"\b(vs\.?|versus|compar|choosing|trade-?off)", t):
        candidates.append("comparison_of_approaches")
    if re.search(r"\b(pitfall|risk|vulnerab|bug|outage|leak|misconfig|debt|problem|fail)", t):
        candidates.append("analysis_of_real_problem")
    if re.search(r"\b(how|guide|pattern|checklist|tuning|setting up|getting started)", t):
        candidates.append("technical_demonstration")
    candidates += ["practical_implications", "reasoned_question"]
    angle_type = next((c for c in candidates if c not in exclude_types), "reasoned_question")
    who = audience or "engineers"
    topic = subject or "this area"
    angle = {
        "documented_personal_lesson": f"What my own {topic} work taught me about this — and the one thing I'd do "
                                      f"differently (grounded in my documented experience)",
        "comparison_of_approaches": f"A side-by-side look at the competing approaches for {who}: when each one "
                                    f"wins, and the trade-off people underestimate",
        "analysis_of_real_problem": f"Unpacking the real-world problem behind this for {who} working with {topic}: "
                                    f"root cause, warning signs, and a practical mitigation",
        "technical_demonstration": f"A small, concrete {topic} walkthrough showing how to apply this, with the "
                                   f"gotchas worth testing first",
        "practical_implications": f"Three practical implications of this for {who} using {topic} day to day",
        "reasoned_question": f"An open question for {who}: does this change how we should approach {topic}? "
                             f"Here is my reasoning — I'd like informed counterpoints",
    }[angle_type]
    fmt = {"comparison_of_approaches": "comparison post", "technical_demonstration": "how-to post",
           "reasoned_question": "discussion prompt", "documented_personal_lesson": "lesson-learned post"}.get(
        angle_type, "insight post")
    return angle_type, angle, fmt


def _relevance(cluster_text: str, claims_by_subject: dict[str, float], pillar_subjects: list[str]) -> float:
    mentioned = find_skills(cluster_text)
    if not mentioned:
        return 20.0
    best = max((claims_by_subject.get(s, 0.0) for s in mentioned), default=0.0)
    pillar_hit = any(s in mentioned for s in pillar_subjects)
    return min(100.0, 30 + 60 * best + (10 if pillar_hit else 0))


def _originality(fp: str, previous: list[str], angle_type: str) -> tuple[float, float]:
    max_sim = max((jaccard(fp.split(), p.split()) for p in previous if p), default=0.0)
    bonus = {"documented_personal_lesson": 15, "technical_demonstration": 10, "comparison_of_approaches": 10,
             "analysis_of_real_problem": 10}.get(angle_type, 0)
    return max(0.0, min(100.0, 85 - 70 * max_sim + bonus)), max_sim


def discover(db: Session, user: User, pillar_ids: list[uuid.UUID] | None = None,
             providers: list[ResearchProvider] | None = None, per_pillar: int = 6) -> dict[str, Any]:
    pillars = list(db.scalars(select(ContentPillar).where(ContentPillar.user_id == user.id,
                                                          ContentPillar.status == "approved")).all())
    if pillar_ids:
        pillars = [p for p in pillars if p.id in set(pillar_ids)]
    if not pillars:
        raise ValidationFailed("Approve at least one content pillar before discovering topics",
                               code="no_approved_pillars")
    providers = providers or get_providers()
    weights = scoring.validate_weights(user.topic_score_weights)
    claims = approved_claims(db, user)
    claims_by_subject: dict[str, float] = {}
    for c in claims:
        w = {"demonstrated_skill": 1.0, "stated_experience": 0.85, "emerging_interest": 0.5}.get(c.claim_type, 0.3)
        claims_by_subject[c.subject] = max(claims_by_subject.get(c.subject, 0.0), w * c.confidence + 0.2)
    exclusions = [e.lower() for e in (user.research_exclusions or []) if e]
    since = datetime.now(UTC) - timedelta(days=120)
    previous_fps = [t.fingerprint for t in db.scalars(select(ResearchTopic).where(
        ResearchTopic.user_id == user.id, ResearchTopic.created_at >= since)).all()]
    previous_fps += [fingerprint(d.angle + " " + d.hook) for d in db.scalars(select(Draft).where(
        Draft.user_id == user.id, Draft.status.in_(("published", "approved", "scheduled")))).all()]
    run_id = uuid.uuid4().hex
    created: list[ResearchTopic] = []
    provider_errors: list[str] = []
    for pillar in pillars:
        docs: list[SourceDocument] = []
        queries = list(dict.fromkeys((pillar.subjects or [])[:3])) or [pillar.name]
        for provider in providers:
            for q in queries:
                try:
                    docs.extend(provider.search(q, limit=8))
                except Exception as exc:
                    provider_errors.append(f"{provider.name}: {type(exc).__name__}")
                    log_event(logger, "research provider failed", logging.WARNING, provider=provider.name,
                              error=type(exc).__name__)
        seen_urls: set[str] = set()
        unique_docs = [d for d in docs if not (d.url in seen_urls or seen_urls.add(d.url))]  # type: ignore[func-returns-value]
        sources = _store_sources(db, user, unique_docs)
        for cluster in _cluster(sources)[:per_pillar]:
            created.append(_build_topic(db, user, pillar, cluster, claims_by_subject, weights, exclusions,
                                        previous_fps, run_id))
            previous_fps.append(created[-1].fingerprint)
    onboarding = dict(user.onboarding_state or {})
    onboarding["topics_discovered"] = True
    user.onboarding_state = onboarding
    audit.record(db, user_id=user.id, event_type="topics.discovered", resource_type="research_topic",
                 metadata={"run_id": run_id, "created": len(created), "provider_errors": provider_errors[:10]})
    db.commit()
    return {"run_id": run_id, "created": len(created), "provider_errors": provider_errors,
            "topics": sorted(created, key=lambda t: -t.score)}


def _build_topic(db: Session, user: User, pillar: ContentPillar, cluster: list[ResearchSource],
                 claims_by_subject: dict[str, float], weights: dict[str, float], exclusions: list[str],
                 previous_fps: list[str], run_id: str, exclude_angle_types: set[str] | None = None,
                 parent_id: uuid.UUID | None = None) -> ResearchTopic:
    lead = cluster[0]
    text = " ".join(s.title + " " + s.excerpt for s in cluster)
    views = [SourceView(s.url, s.domain, s.title, s.excerpt, s.reliability, s.published_at, s.event_date,
                        s.injection_suspected) for s in cluster]
    ev = assess(views)
    subjects = list(find_skills(text).keys())
    subject = next((s for s in subjects if s in claims_by_subject), subjects[0] if subjects else pillar.name)
    personal = [r for r in knowledge_search(db, user, lead.title, k=3, role="user") if r["score"] >= 0.2]
    has_personal = bool(personal) and claims_by_subject.get(subject, 0) >= 0.6
    angle_type, angle, fmt = _choose_angle(lead.title, text, has_personal, subject, user.target_audience or "",
                                           exclude_angle_types or set())
    # §9.3 originality: the angle must add something, never just restate the headline.
    if similarity(angle, lead.title) > 0.6:
        angle_type, angle, fmt = _choose_angle(lead.title, "", False, subject, user.target_audience or "",
                                               {angle_type, *(exclude_angle_types or set())})
    fp = fingerprint(lead.title + " " + angle_type + " " + subject)
    originality, max_sim = _originality(fp, previous_fps, angle_type)
    inputs = scoring.ScoreInputs(
        # Learned feedback affinity nudges ranking only (bounded ±10 points); never policy.
        relevance=_relevance(text, claims_by_subject, pillar.subjects or []) + 20 * pillar_affinity(user, pillar.name),
        usefulness=scoring.usefulness_score(text, user.target_audience or ""),
        timeliness=scoring.timeliness_score(ev.newest_published_at),
        originality=originality,
        discussion=scoring.discussion_score(text, max((s.discussion_signal for s in cluster), default=0.0)),
        evidence=ev.strength,
    )
    score, breakdown = scoring.compute(inputs, weights)
    exclusion_reasons: list[str] = []
    risk_flags: list[str] = []
    if ev.strength < scoring.MIN_EVIDENCE:
        exclusion_reasons.append("insufficient_evidence")
    if len(ev.conflicts) >= 2:
        exclusion_reasons.append("serious_factual_conflicts")
    if any(ex in text.lower() for ex in exclusions):
        exclusion_reasons.append("matches_topic_exclusions")
    if SENSITIVE_SUBJECTS.search(text):
        risk_flags.append("sensitive_subject")
    if any(s.injection_suspected for s in cluster):
        risk_flags.append("source_contains_instructions")
    if any(s.provider == "fixture" for s in cluster):
        risk_flags.append("sample_data_not_current_news")
    status = "excluded" if exclusion_reasons else ("duplicate" if max_sim >= 0.75 else "candidate")
    why = (f"Relevant to your '{pillar.name}' pillar and {subject}. "
           f"{len(cluster)} source(s) across {ev.distinct_domains} domain(s) support it"
           + (f"; newest published {ev.newest_published_at:%Y-%m-%d}" if ev.newest_published_at else
              "; publication dates unknown") + ".")
    topic = ResearchTopic(
        user_id=user.id, title=lead.title[:500], angle=angle, angle_type=angle_type, content_pillar=pillar.name,
        pillar_id=pillar.id, target_audience=user.target_audience or "technology professionals",
        why_it_matters=why, suggested_format=fmt, score=0.0 if exclusion_reasons else score,
        score_breakdown={**breakdown, "raw_score": score, "max_similarity_to_previous": round(max_sim, 2)},
        research_status=status, exclusion_reasons=exclusion_reasons,
        source_references=[{"source_id": str(s.id), "url": s.url, "title": s.title, "domain": s.domain,
                            "publisher": s.publisher, "reliability": s.reliability,
                            "published_at": s.published_at.isoformat() if s.published_at else None,
                            "event_date": s.event_date.isoformat() if s.event_date else None,
                            "retrieved_at": s.retrieved_at.isoformat() if s.retrieved_at else None,
                            "excerpt": s.excerpt[:400], "provider": s.provider,
                            "injection_suspected": s.injection_suspected} for s in cluster],
        personal_references=[{**r["source_reference"], "excerpt": r["text"][:300], "score": r["score"]}
                             for r in personal] if has_personal else [],
        risk_flags=risk_flags, uncertainty_flags=ev.uncertainty + ev.conflicts,
        publication_date=ev.newest_published_at,
        event_date=next((s.event_date for s in cluster if s.event_date), None),
        is_breaking=ev.is_breaking, fingerprint=fp, discovery_run_id=run_id, parent_topic_id=parent_id,
    )
    db.add(topic)
    db.flush()
    return topic


def set_topic_status(db: Session, user: User, topic: ResearchTopic, action: str) -> ResearchTopic:
    mapping = {"approve": "approved", "reject": "rejected", "save": "saved"}
    if action not in mapping:
        raise ValidationFailed("action must be approve, reject or save")
    if topic.research_status == "excluded" and action == "approve":
        raise ValidationFailed("Excluded topics cannot be approved: " + ", ".join(topic.exclusion_reasons),
                               code="topic_excluded")
    topic.research_status = mapping[action]
    audit.record(db, user_id=user.id, event_type=f"topic.{mapping[action]}", resource_type="research_topic",
                 resource_id=topic.id)
    db.commit()
    return topic


def alternatives(db: Session, user: User, topic: ResearchTopic, count: int = 2) -> list[ResearchTopic]:
    """Request alternative angles for the same evidence (FR-038, FR-051)."""
    pillar = db.get(ContentPillar, topic.pillar_id) if topic.pillar_id else None
    if pillar is None:
        raise NotFoundError("Pillar for topic no longer exists")
    ids = [uuid.UUID(r["source_id"]) for r in topic.source_references if r.get("source_id")]
    cluster = list(db.scalars(select(ResearchSource).where(ResearchSource.id.in_(ids))).all())
    if not cluster:
        raise ValidationFailed("No stored sources to build alternatives from")
    claims_by_subject = {c.subject: c.confidence for c in approved_claims(db, user)}
    weights = scoring.validate_weights(user.topic_score_weights)
    used = {topic.angle_type}
    out: list[ResearchTopic] = []
    previous: list[str] = []  # alternatives intentionally share evidence with the parent topic
    for _ in range(count):
        alt = _build_topic(db, user, pillar, cluster, claims_by_subject, weights,
                           [e.lower() for e in user.research_exclusions or []], previous,
                           topic.discovery_run_id or "", exclude_angle_types=set(used), parent_id=topic.id)
        used.add(alt.angle_type)
        out.append(alt)
    db.commit()
    return out
