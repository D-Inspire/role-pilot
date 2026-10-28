"""Idempotency keys for state-changing requests.

Clients send ``Idempotency-Key``. The first response for (user, key, endpoint) is stored;
replays with the same body return the stored response, replays with a different body are
rejected with 409 so a reused key can never trigger a second, different action.
"""

from __future__ import annotations

import json
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError
from app.core.security import sha256_hex
from app.models.system import IdempotencyRecord


def request_fingerprint(body: Any) -> str:
    return sha256_hex(json.dumps(body, sort_keys=True, default=str))


def lookup(db: Session, user_id: uuid.UUID, key: str | None, endpoint: str, body: Any) -> IdempotencyRecord | None:
    if not key:
        return None
    rec = db.scalar(
        select(IdempotencyRecord).where(
            IdempotencyRecord.user_id == user_id, IdempotencyRecord.key == key, IdempotencyRecord.endpoint == endpoint
        )
    )
    if rec and rec.request_hash != request_fingerprint(body):
        raise ConflictError("Idempotency-Key was already used with a different request", code="idempotency_mismatch")
    return rec


def store(db: Session, user_id: uuid.UUID, key: str | None, endpoint: str, body: Any, status: int,
          response: dict[str, Any]) -> None:
    if not key:
        return
    rec = IdempotencyRecord(
        user_id=user_id,
        key=key[:128],
        endpoint=endpoint,
        request_hash=request_fingerprint(body),
        response_status=status,
        response_body=json.loads(json.dumps(response, default=str)),
    )
    db.add(rec)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Concurrent request with the same Idempotency-Key", code="idempotency_conflict") from exc
