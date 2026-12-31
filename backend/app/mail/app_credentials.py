"""Each user's own OAuth app for mailbox access (MAIL-006) — there is no shared/operator app and no env keys.

The user registers an app in Google Cloud or Microsoft Entra (guided by ``setup_guide``), then saves its Client ID
and secret here. They're encrypted at rest, never returned (only a masked hint), and used for that user only.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import audit
from app.core.errors import ValidationFailed
from app.core.security import token_encryptor
from app.models.publishing import SecretRecord
from app.models.user import User

OAUTH_PROVIDERS = ("gmail", "microsoft")


@dataclass(frozen=True)
class MailAppCredentials:
    client_id: str
    client_secret: str
    tenant: str = "common"  # Microsoft only: "common" covers work/school and personal accounts


def _purpose(provider: str) -> str:
    return f"mail_app:{provider}"


def _record(db: Session, user_id: uuid.UUID, provider: str) -> SecretRecord | None:
    return db.scalar(select(SecretRecord).where(SecretRecord.user_id == user_id,
                                                SecretRecord.purpose == _purpose(provider)))


def get(db: Session, user_id: uuid.UUID, provider: str) -> MailAppCredentials | None:
    rec = _record(db, user_id, provider)
    if rec is None:
        return None
    data = json.loads(token_encryptor().decrypt_str(rec.ciphertext))
    return MailAppCredentials(data["client_id"], data["client_secret"], data.get("tenant") or "common")


def save(db: Session, user: User, provider: str, client_id: str, client_secret: str, tenant: str | None) -> None:
    if provider not in OAUTH_PROVIDERS:
        raise ValidationFailed("Unsupported mail provider")
    client_id, client_secret = client_id.strip(), client_secret.strip()
    tenant = (tenant or "common").strip() or "common"
    if not client_id or not client_secret:
        raise ValidationFailed("Both the Client ID and the client secret are required")
    if any(ch in client_id + client_secret + tenant for ch in " \r\n\t"):
        raise ValidationFailed("Paste the values without spaces or line breaks")
    payload = token_encryptor().encrypt_str(json.dumps({"client_id": client_id, "client_secret": client_secret,
                                                        "tenant": tenant}))
    rec = _record(db, user.id, provider)
    if rec is None:
        db.add(SecretRecord(user_id=user.id, purpose=_purpose(provider), ciphertext=payload))
    else:
        rec.ciphertext = payload
    audit.record(db, user_id=user.id, event_type="mail.app_credentials_saved", resource_type="user",
                 resource_id=user.id, metadata={"provider": provider})  # never the values
    db.commit()


def remove(db: Session, user: User, provider: str) -> bool:
    rec = _record(db, user.id, provider)
    if rec is None:
        return False
    db.delete(rec)
    audit.record(db, user_id=user.id, event_type="mail.app_credentials_removed", resource_type="user",
                 resource_id=user.id, metadata={"provider": provider})
    db.commit()
    return True


def mask(value: str) -> str:
    return value if len(value) <= 8 else f"{value[:4]}…{value[-4:]}"
