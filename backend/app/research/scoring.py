"""Topic ranking (§9): Score = 0.25R + 0.20U + 0.15T + 0.15O + 0.10D + 0.15E, weights configurable."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from app.core.errors import ValidationFailed

DEFAULT_WEIGHTS: dict[str, float] = {
    "relevance": 0.25,
    "usefulness": 0.20,
    "timeliness": 0.15,
    "originality": 0.15,
    "discussion": 0.10,
    "evidence": 0.15,
}
MIN_EVIDENCE = 25.0  # below this a topic is excluded regardless of score
SCORE_VERSION = "topic-score-v1"

USEFUL = re.compile(r"\b(how|guide|tutorial|lessons?|best practices?|pitfalls?|migration|performance|security|"
                    r"cost|release|introduc|launch|deprecat|benchmark|patterns?|checklist|vulnerabilit)\w*",
                    re.IGNORECASE)
DEBATE = re.compile(r"\b(vs\.?|versus|debate|controvers|should|why|is .* dead|hot take|trade-?offs?|opinion)\b",
                    re.IGNORECASE)


def validate_weights(weights: dict[str, Any] | None) -> dict[str, float]:
    if not weights:
        return dict(DEFAULT_WEIGHTS)
    unknown = set(weights) - set(DEFAULT_WEIGHTS)
    if unknown:
        raise ValidationFailed(f"Unknown weight keys: {sorted(unknown)}")
    merged = {**DEFAULT_WEIGHTS, **{k: float(v) for k, v in weights.items()}}
    if any(v < 0 for v in merged.values()):
        raise ValidationFailed("Weights must be non-negative")
    total = sum(merged.values())
    if abs(total - 1.0) > 0.01:
        raise ValidationFailed(f"Weights must sum to 1.0 (got {total:.2f})")
    return merged


@dataclass
class ScoreInputs:
    relevance: float
    usefulness: float
    timeliness: float
    originality: float
    discussion: float
    evidence: float


def timeliness_score(newest: datetime | None, now: datetime | None = None) -> float:
    if newest is None:
        return 30.0  # unknown recency is not treated as timely
    days = max(0.0, ((now or datetime.now(UTC)) - newest).total_seconds() / 86400)
    if days <= 2:
        return 100.0
    if days <= 7:
        return 85.0
    if days <= 30:
        return 65.0
    if days <= 90:
        return 40.0
    return 20.0


def usefulness_score(text: str, audience: str) -> float:
    hits = len(set(m.group(0).lower() for m in USEFUL.finditer(text)))
    base = 40 + 15 * min(hits, 4)
    if audience and any(w in text.lower() for w in audience.lower().split() if len(w) > 3):
        base += 10
    return float(min(100, base))


def discussion_score(text: str, signal: float) -> float:
    return float(min(100, 30 + 40 * signal + (25 if DEBATE.search(text) else 0)))


def compute(inputs: ScoreInputs, weights: dict[str, float]) -> tuple[float, dict[str, Any]]:
    components = {k: round(max(0.0, min(100.0, getattr(inputs, k))), 1) for k in DEFAULT_WEIGHTS}
    score = sum(weights[k] * components[k] for k in DEFAULT_WEIGHTS)
    breakdown = {
        "components": components,
        "weights": weights,
        "weighted": {k: round(weights[k] * components[k], 2) for k in DEFAULT_WEIGHTS},
        "version": SCORE_VERSION,
    }
    return round(score, 1), breakdown
