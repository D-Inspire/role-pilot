"""Adapter registry and the encrypted token vault."""

from __future__ import annotations

import json
import uuid
from dataclasses import asdict

from sqlalchemy.orm import Session

from app.core.errors import NotFoundError, ValidationFailed
from app.core.security import token_encryptor
from app.integrations.base import SocialAdapter, TokenBundle
from app.models.publishing import SecretRecord

_ADAPTERS: dict[str, type[SocialAdapter]] = {}


def _load() -> dict[str, type[SocialAdapter]]:
    if not _ADAPTERS:
        from app.integrations.facebook import FacebookPagesAdapter
        from app.integrations.linkedin import LinkedInAdapter
        from app.integrations.x import XAdapter

        _ADAPTERS.update({"linkedin": LinkedInAdapter, "facebook": FacebookPagesAdapter, "x": XAdapter})
    return _ADAPTERS


def get_adapter(platform: str) -> SocialAdapter:
    cls = _load().get(platform)
    if cls is None:
        raise ValidationFailed(f"Unsupported platform '{platform}'")
    return cls()


def store_token(db: Session, user_id: uuid.UUID, purpose: str, bundle: TokenBundle) -> SecretRecord:
    rec = SecretRecord(user_id=user_id, purpose=purpose,
                       ciphertext=token_encryptor().encrypt_str(json.dumps(asdict(bundle))))
    db.add(rec)
    db.flush()
    return rec


def load_token(db: Session, reference: uuid.UUID | None) -> TokenBundle:
    if reference is None:
        raise NotFoundError("No stored credentials for this account")
    rec = db.get(SecretRecord, reference)
    if rec is None:
        raise NotFoundError("Stored credentials not found")
    return TokenBundle(**json.loads(token_encryptor().decrypt_str(rec.ciphertext)))


def delete_token(db: Session, reference: uuid.UUID | None) -> None:
    if reference is None:
        return
    rec = db.get(SecretRecord, reference)
    if rec is not None:
        db.delete(rec)
