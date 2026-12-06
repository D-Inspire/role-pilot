"""Account connection lifecycle: OAuth start/callback, permission checks, verify, disconnect
(FR-068 … FR-073, SEC-012). Social passwords are never requested or stored."""

from __future__ import annotations

import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlencode

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import audit
from app.core.config import get_settings
from app.core.errors import PolicyViolation, ValidationFailed
from app.core.security import hash_token, token_encryptor
from app.integrations.app_credentials import user_credentials
from app.integrations.base import PublishError, SocialAdapter, TokenBundle, pkce_pair
from app.integrations.registry import adapter_for_account, delete_token, get_adapter, load_token, store_token
from app.models.publishing import ConnectedAccount, OAuthState, PublishingJob
from app.models.user import User


def _live_enabled(platform: str) -> bool:
    s = get_settings()
    flag = {"linkedin": s.linkedin_enabled, "facebook": s.facebook_enabled, "x": s.x_enabled}[platform]
    creds = {"linkedin": s.linkedin_client_id, "facebook": s.meta_app_id, "x": s.x_client_id}[platform]
    return bool(flag and creds)


MOBILE_STATE_SUFFIX = ".m"  # part of the hashed state, so it can't be added or stripped without failing lookup


def start_connect(db: Session, user: User, platform: str, client: str = "web") -> dict[str, Any]:
    if platform not in ("linkedin", "facebook", "x"):
        raise ValidationFailed("Unsupported platform")
    s = get_settings()
    own = user_credentials(db, user.id, platform)
    if own is None and s.integrations_mode == "live" and not _live_enabled(platform):
        raise PolicyViolation(f"{platform} publishing is disabled by capability flag until its API access and "
                              "terms are verified (see SOURCE_VALIDATION.md)", code="integration_disabled")
    state = secrets.token_urlsafe(32) + (MOBILE_STATE_SUFFIX if client == "mobile" else "")
    verifier, challenge = pkce_pair()
    db.add(OAuthState(user_id=user.id, platform=platform, state_hash=hash_token(state),
                      code_verifier_enc=token_encryptor().encrypt_str(verifier),
                      expires_at=datetime.now(UTC) + timedelta(minutes=10)))
    db.commit()
    adapter = _connect_adapter(db, user.id, platform)
    if adapter.sandbox:
        url = f"{s.api_base_url}{s.api_prefix}/integrations/sandbox/authorize?" + urlencode(
            {"platform": platform, "state": state})
    else:
        url = adapter.authorize(state, challenge)
    return {"authorization_url": url, "platform": platform, "sandbox": adapter.sandbox,
            "own_app": own is not None, "required_permissions": list(adapter.required_scopes)}


def _connect_adapter(db: Session, user_id: uuid.UUID, platform: str) -> SocialAdapter:
    """A user's own developer app always connects live; otherwise the global mode and the shared app apply."""
    own = user_credentials(db, user_id, platform)
    return get_adapter(platform, sandbox=False, credentials=own) if own else get_adapter(platform)


def complete_connect(db: Session, platform: str, state: str, code: str) -> list[ConnectedAccount]:
    rec = db.scalar(select(OAuthState).where(OAuthState.state_hash == hash_token(state)))
    if rec is None or rec.platform != platform or rec.used_at is not None or rec.expires_at < datetime.now(UTC):
        raise ValidationFailed("Invalid or expired authorization state", code="invalid_oauth_state")
    rec.used_at = datetime.now(UTC)
    user = db.get(User, rec.user_id)
    assert user is not None
    adapter = _connect_adapter(db, user.id, platform)
    verifier = token_encryptor().decrypt_str(rec.code_verifier_enc or "")
    try:
        bundle = adapter.exchange_code(code, verifier)
        identities = adapter.verify_connection(bundle)
    except PublishError as exc:
        db.commit()
        raise ValidationFailed(f"Authorization failed: {exc.message}", code="oauth_failed") from exc
    if not identities:
        db.commit()
        raise ValidationFailed("No publishable accounts or Pages were found for this authorization",
                               code="no_accounts")
    missing = [p for p in adapter.required_scopes if p not in bundle.scopes]
    accounts: list[ConnectedAccount] = []
    for ident in identities:
        token = TokenBundle(access_token=ident.access_token, scopes=bundle.scopes) if ident.access_token else bundle
        acct = db.scalar(select(ConnectedAccount).where(ConnectedAccount.user_id == user.id,
                                                        ConnectedAccount.platform == platform,
                                                        ConnectedAccount.external_account_id == ident.external_id))
        if acct is None:
            acct = ConnectedAccount(user_id=user.id, platform=platform, account_type=ident.account_type,
                                    external_account_id=ident.external_id,
                                    status="enabled" if len(identities) == 1 else "disabled")
            db.add(acct)
        else:
            delete_token(db, acct.token_reference)
        secret = store_token(db, user.id, f"{platform}_token", token)
        acct.token_reference = secret.id
        acct.display_name = ident.display_name
        acct.granted_permissions = bundle.scopes
        # FR-069: verify permissions before enabling publishing.
        acct.authorization_status = "insufficient_permissions" if missing else "connected"
        acct.last_error = f"Missing permissions: {', '.join(missing)}" if missing else None
        acct.token_expires_at = datetime.now(UTC) + timedelta(seconds=bundle.expires_in) if bundle.expires_in else None
        acct.last_verified_at = datetime.now(UTC)
        acct.is_sandbox = adapter.sandbox
        accounts.append(acct)
    db.flush()
    for acct in accounts:
        audit.record(db, user_id=user.id, event_type="integration.connected", resource_type="connected_account",
                     resource_id=acct.id, metadata={"platform": platform, "status": acct.authorization_status,
                                                    "permissions": acct.granted_permissions,
                                                    "sandbox": acct.is_sandbox})
    db.commit()
    return accounts


def verify_account(db: Session, user: User, acct: ConnectedAccount) -> ConnectedAccount:
    adapter = adapter_for_account(db, acct)
    try:
        bundle = load_token(db, acct.token_reference)
        ids = adapter.verify_connection(bundle) if acct.account_type != "page" else [None]
        if acct.account_type != "page" and not any(i and i.external_id == acct.external_account_id for i in ids):
            acct.authorization_status = "error"
            acct.last_error = "Authorized identity no longer matches this account"
        else:
            missing = [p for p in adapter.required_scopes if p not in (bundle.scopes or [])]
            acct.authorization_status = "insufficient_permissions" if missing else "connected"
            acct.last_error = f"Missing permissions: {', '.join(missing)}" if missing else None
    except PublishError as exc:
        acct.authorization_status = "revoked" if exc.category == "auth" else "error"
        acct.last_error = exc.message
    except Exception as exc:
        acct.authorization_status = "error"
        acct.last_error = type(exc).__name__
    acct.last_verified_at = datetime.now(UTC)
    audit.record(db, user_id=user.id, event_type="integration.verified", resource_type="connected_account",
                 resource_id=acct.id, metadata={"status": acct.authorization_status})
    db.commit()
    return acct


def set_account_status(db: Session, user: User, acct: ConnectedAccount, status: str) -> ConnectedAccount:
    if status not in ("enabled", "paused", "disabled"):
        raise ValidationFailed("status must be enabled, paused or disabled")
    acct.status = status
    audit.record(db, user_id=user.id, event_type="integration.status_changed", resource_type="connected_account",
                 resource_id=acct.id, metadata={"status": status})
    db.commit()
    return acct


def disconnect(db: Session, user: User, acct: ConnectedAccount) -> dict[str, Any]:
    """Revoke at the platform (best effort), destroy stored tokens, cancel pending jobs."""
    revoked_remote = False
    try:
        bundle = load_token(db, acct.token_reference)
        adapter_for_account(db, acct).revoke_connection(bundle)
        revoked_remote = True
    except Exception:
        revoked_remote = False
    delete_token(db, acct.token_reference)
    acct.token_reference = None
    acct.authorization_status = "revoked"
    acct.status = "disabled"
    cancelled = 0
    for job in db.scalars(select(PublishingJob).where(PublishingJob.connected_account_id == acct.id,
                                                      PublishingJob.status.in_(("queued", "scheduled")))).all():
        job.status = "cancelled"
        job.last_error_code = "account_disconnected"
        cancelled += 1
    audit.record(db, user_id=user.id, event_type="integration.disconnected", resource_type="connected_account",
                 resource_id=acct.id, metadata={"remote_revocation": revoked_remote, "jobs_cancelled": cancelled})
    db.commit()
    return {"revoked_at_platform": revoked_remote, "tokens_deleted": True, "jobs_cancelled": cancelled,
            "note": "Disconnecting does not delete posts already published or data stored in RolePilot. "
                    "Use Settings → Privacy to delete stored data."}
