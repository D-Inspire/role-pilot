"""Publishing idempotency (FR-064): one job identity per draft content × destination.

The key is derived from the draft id, destination account and *content hash*. Re-scheduling the
same content to the same account reuses the same job row, and the unique constraint on
``publishing_jobs.idempotency_key`` makes a concurrent duplicate insert impossible.
"""

from __future__ import annotations

import uuid

from app.core.security import sha256_hex


def job_key(draft_id: uuid.UUID, account_id: uuid.UUID | None, content_hash: str) -> str:
    return "pub_" + sha256_hex(f"{draft_id}:{account_id or 'manual'}:{content_hash}")[:48]
