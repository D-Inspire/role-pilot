"""Draft publishing state machine (FR-055/056). Mirrored by a PostgreSQL trigger in the
initial migration so invalid transitions are rejected even outside the application."""

from __future__ import annotations

from app.core.errors import InvalidStateTransition

DRAFT_TRANSITIONS: dict[str, set[str]] = {
    "draft": {"needs_review", "approved", "scheduled", "rejected", "cancelled"},
    "needs_review": {"approved", "scheduled", "rejected", "draft", "cancelled"},
    "approved": {"scheduled", "publishing", "needs_review", "cancelled", "rejected", "failed"},
    "scheduled": {"publishing", "cancelled", "needs_review", "approved", "failed"},
    "publishing": {"published", "failed", "scheduled", "needs_review"},
    "failed": {"publishing", "scheduled", "needs_review", "cancelled", "approved", "published"},
    "published": set(),
    "rejected": {"draft", "needs_review"},
    "cancelled": {"draft", "needs_review"},
}


def can_transition(current: str, target: str) -> bool:
    return current == target or target in DRAFT_TRANSITIONS.get(current, set())


def transition(obj: object, target: str, field: str = "status") -> None:
    current = getattr(obj, field)
    if not can_transition(current, target):
        raise InvalidStateTransition(f"Cannot move from '{current}' to '{target}'",
                                     details={"from": current, "to": target})
    setattr(obj, field, target)
