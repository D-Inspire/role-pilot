"""Audit trail service (FR-066, SEC-011, JOB-020). Metadata is always redacted."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.logging import correlation_id_var, redact
from app.models.system import AuditEvent

# Fields that must never be stored even in redacted form.
_DROP_KEYS = {"content", "chunk_text", "resume_text", "cover_letter_text", "cv", "message_text", "raw"}


def _clean(metadata: dict[str, Any]) -> dict[str, Any]:
    cleaned = {k: v for k, v in metadata.items() if k not in _DROP_KEYS}
    result = redact(cleaned)
    assert isinstance(result, dict)
    return result


def record(
    db: Session,
    *,
    user_id: uuid.UUID | None,
    event_type: str,
    resource_type: str,
    resource_id: uuid.UUID | str | None = None,
    actor_type: str = "user",
    metadata: dict[str, Any] | None = None,
) -> AuditEvent:
    event = AuditEvent(
        user_id=user_id,
        event_type=event_type,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        actor_type=actor_type,
        event_metadata=_clean(metadata or {}),
        correlation_id=correlation_id_var.get(),
    )
    db.add(event)
    return event
