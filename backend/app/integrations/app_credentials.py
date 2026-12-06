"""Per-user social platform app credentials ("bring your own developer app").

Every user authorizes RolePilot on each platform with OAuth, and their access tokens are stored per user — posts always
go to the account that user connected. The *app* credentials (LinkedIn Client ID/secret, Meta App ID/secret, X Client
ID/secret) identify the developer app those users authorize. By default that is the shared app configured by the
operator in the environment. A user can instead register their own developer app and save its credentials here: they
are encrypted at rest, never returned by the API, and take priority over the shared app for that user only.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import audit
from app.core.config import get_settings
from app.core.errors import ValidationFailed
from app.core.security import token_encryptor
from app.models.publishing import SecretRecord
from app.models.user import User

PLATFORMS = ("linkedin", "facebook", "x")
LABELS = {
    "linkedin": ("Client ID", "Client secret"),
    "facebook": ("App ID", "App secret"),
    "x": ("Client ID", "Client secret (optional for public PKCE apps)"),
}
DEVELOPER_PORTALS = {
    "linkedin": "https://www.linkedin.com/developers/apps",
    "facebook": "https://developers.facebook.com/apps",
    "x": "https://developer.x.com/en/portal/dashboard",
}


@dataclass(frozen=True)
class AppCredentials:
    client_id: str
    client_secret: str | None
    source: str  # "user" (their own app) | "shared" (operator's app from the environment)


def _purpose(platform: str) -> str:
    return f"app_credentials:{platform}"


def _record(db: Session, user_id: uuid.UUID, platform: str) -> SecretRecord | None:
    return db.scalar(select(SecretRecord).where(SecretRecord.user_id == user_id,
                                                SecretRecord.purpose == _purpose(platform)))


def user_credentials(db: Session, user_id: uuid.UUID, platform: str) -> AppCredentials | None:
    rec = _record(db, user_id, platform)
    if rec is None:
        return None
    data = json.loads(token_encryptor().decrypt_str(rec.ciphertext))
    return AppCredentials(data["client_id"], data.get("client_secret") or None, "user")


def shared_credentials(platform: str) -> AppCredentials | None:
    s = get_settings()
    cid = {"linkedin": s.linkedin_client_id, "facebook": s.meta_app_id, "x": s.x_client_id}[platform]
    secret = {"linkedin": s.linkedin_client_secret, "facebook": s.meta_app_secret, "x": s.x_client_secret}[platform]
    if not cid:
        return None
    return AppCredentials(cid, secret.get_secret_value() if secret else None, "shared")


def resolve(db: Session, user_id: uuid.UUID, platform: str) -> AppCredentials | None:
    """The user's own app wins; otherwise the operator's shared app (if configured)."""
    return user_credentials(db, user_id, platform) or shared_credentials(platform)


def save(db: Session, user: User, platform: str, client_id: str, client_secret: str | None) -> None:
    if platform not in PLATFORMS:
        raise ValidationFailed(f"Unsupported platform '{platform}'")
    client_id = client_id.strip()
    client_secret = (client_secret or "").strip() or None
    if not client_id:
        raise ValidationFailed(f"{LABELS[platform][0]} is required")
    if platform in ("linkedin", "facebook") and not client_secret:
        raise ValidationFailed(f"{LABELS[platform][1]} is required for {platform}")
    payload = token_encryptor().encrypt_str(json.dumps({"client_id": client_id, "client_secret": client_secret}))
    rec = _record(db, user.id, platform)
    if rec is None:
        db.add(SecretRecord(user_id=user.id, purpose=_purpose(platform), ciphertext=payload))
    else:
        rec.ciphertext = payload
    audit.record(db, user_id=user.id, event_type="integration.app_credentials_saved", resource_type="user",
                 resource_id=user.id, metadata={"platform": platform})  # never the values
    db.commit()


def remove(db: Session, user: User, platform: str) -> bool:
    rec = _record(db, user.id, platform)
    if rec is None:
        return False
    db.delete(rec)
    audit.record(db, user_id=user.id, event_type="integration.app_credentials_removed", resource_type="user",
                 resource_id=user.id, metadata={"platform": platform})
    db.commit()
    return True


def mask(value: str) -> str:
    return value if len(value) <= 6 else f"{value[:3]}…{value[-3:]}"
