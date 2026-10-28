"""Preference learning from explicit feedback (FR-078/079).

Learned preferences only influence *ranking and generation defaults*. They are stored separately
from publishing policy and are never read by the policy engine, so feedback can never bypass
publishing rules (Phase 7 exit criterion).
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.models.content import Draft
from app.models.research import ResearchTopic
from app.models.user import User

MAX_AFFINITY = 0.5
LABEL_EFFECTS = {"too_long": ("length", -1), "too_short": ("length", 1), "too_generic": ("originality", 1),
                 "great": ("quality", 1), "off_topic": ("quality", -1), "not_my_voice": ("voice", -1)}


def learn_from_feedback(db: Session, user: User, draft: Draft, rating: int | None, label: str | None) -> dict[str, Any]:
    prefs: dict[str, Any] = dict(user.learned_preferences or {})
    affinity: dict[str, float] = dict(prefs.get("pillar_affinity", {}))
    topic = db.get(ResearchTopic, draft.topic_id) if draft.topic_id else None
    if topic and rating is not None:
        cur = float(affinity.get(topic.content_pillar, 0.0))
        affinity[topic.content_pillar] = round(max(-MAX_AFFINITY, min(MAX_AFFINITY, cur + (rating - 3) * 0.05)), 3)
    prefs["pillar_affinity"] = affinity
    if label in LABEL_EFFECTS:
        dim, delta = LABEL_EFFECTS[label]
        signals: dict[str, int] = dict(prefs.get("signals", {}))
        signals[dim] = int(signals.get(dim, 0)) + delta
        prefs["signals"] = signals
        if dim == "length":
            order = ["short", "medium", "long"]
            idx = order.index(user.default_length) if user.default_length in order else 1
            if abs(signals[dim]) >= 3:  # only adjust a default after repeated, consistent feedback
                user.default_length = order[max(0, min(2, idx + (1 if signals[dim] > 0 else -1)))]
                signals[dim] = 0
                prefs["signals"] = signals
    user.learned_preferences = prefs
    return prefs


def pillar_affinity(user: User, pillar: str) -> float:
    return float(((user.learned_preferences or {}).get("pillar_affinity") or {}).get(pillar, 0.0))
