"""Each user's connected mailboxes (MAIL-005…006a): connect, test, set default, disconnect. Sends nothing.

Secrets (OAuth tokens or an SMTP app password) are stored encrypted in ``secret_records`` under the user and never
leave the backend. Audit entries record the provider and the address's domain only.
"""

from __future__ import annotations

import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import audit
from app.core.errors import NotFoundError, PolicyViolation, ValidationFailed
from app.core.security import hash_token, token_encryptor
from app.integrations.base import pkce_pair
from app.mail import app_credentials, oauth, smtp
from app.mail.recipients import normalize
from app.models.jobs import VerifiedFact
from app.models.mail import MailAccount
from app.models.publishing import OAuthState, SecretRecord
from app.models.user import User

MOBILE_STATE_SUFFIX = ".m"  # inside the hashed state, so it can't be added or stripped without failing lookup
STATE_TTL = timedelta(minutes=10)


def _domain(email: str) -> str:
    return email.rpartition("@")[2]


def _store_secret(db: Session, user_id: Any, purpose: str, plaintext: str, existing: Any = None) -> SecretRecord:
    rec = db.get(SecretRecord, existing) if existing else None
    if rec is None:
        rec = SecretRecord(user_id=user_id, purpose=purpose, ciphertext=token_encryptor().encrypt_str(plaintext))
        db.add(rec)
    else:
        rec.ciphertext, rec.rotated_at = token_encryptor().encrypt_str(plaintext), datetime.now(UTC)
    db.flush()
    return rec


def _secret(db: Session, acct: MailAccount) -> str | None:
    rec = db.get(SecretRecord, acct.token_reference) if acct.token_reference else None
    return token_encryptor().decrypt_str(rec.ciphertext) if rec else None


def smtp_password(db: Session, acct: MailAccount) -> str | None:
    return _secret(db, acct) if acct.provider == "smtp" else None


def applicant_email(db: Session, user: User) -> str | None:
    fact = db.scalar(select(VerifiedFact).where(VerifiedFact.user_id == user.id, VerifiedFact.fact_key == "email"))
    return fact.value_enc.strip() if fact and fact.value_enc else None


def list_accounts(db: Session, user: User) -> list[MailAccount]:
    return list(db.scalars(select(MailAccount).where(MailAccount.user_id == user.id)
                           .order_by(MailAccount.is_default.desc(), MailAccount.created_at)))


def default_account(db: Session, user: User) -> MailAccount | None:
    return db.scalar(select(MailAccount).where(MailAccount.user_id == user.id, MailAccount.is_default.is_(True)))


def _upsert(db: Session, user: User, provider: str, email: str) -> tuple[MailAccount, bool]:
    acct = db.scalar(select(MailAccount).where(MailAccount.user_id == user.id, MailAccount.provider == provider,
                                               MailAccount.email_address == email))
    if acct is not None:
        return acct, False
    acct = MailAccount(user_id=user.id, provider=provider, email_address=email,
                       is_default=default_account(db, user) is None)
    db.add(acct)
    db.flush()
    return acct, True


# ---------------------------------------------------------------- SMTP --------------------------------------
def add_smtp(db: Session, user: User, *, email: str, display_name: str | None, host: str, port: int, security: str,
             username: str | None, password: str) -> MailAccount:
    address = normalize(email, check_mx=False)
    host = smtp.validate_server(host, port, security)
    login = (username or "").strip() or address
    password = smtp.app_password(host, password)
    if not password:
        raise ValidationFailed("Paste the app password", code="password_required")
    try:
        smtp.check(host, port, security, login, password)
    except smtp.SMTPCheckError as exc:
        raise ValidationFailed(exc.message, code=f"smtp_{exc.kind}") from exc
    acct, created = _upsert(db, user, "smtp", address)
    acct.smtp_host, acct.smtp_port, acct.smtp_security, acct.smtp_username = host, port, security, login
    acct.display_name = (display_name or "").strip()[:255]
    rec = _store_secret(db, user.id, "mail_smtp", password, acct.token_reference)
    acct.token_reference = rec.id
    acct.status, acct.last_error, acct.last_verified_at = "connected", None, datetime.now(UTC)
    audit.record(db, user_id=user.id, event_type="mail.connected", resource_type="mail_account", resource_id=acct.id,
                 metadata={"provider": "smtp", "domain": _domain(address), "host": host, "reconnected": not created})
    db.commit()
    return acct


# ---------------------------------------------------------------- OAuth -------------------------------------
def start_oauth(db: Session, user: User, provider: str, client: str = "web") -> dict[str, Any]:
    if provider not in app_credentials.OAUTH_PROVIDERS:
        raise ValidationFailed("Unsupported mail provider")
    creds = app_credentials.get(db, user.id, provider)
    if creds is None:
        raise PolicyViolation("Add your own OAuth app's Client ID and secret first (see the setup steps)",
                              code="app_credentials_required")
    state = secrets.token_urlsafe(32) + (MOBILE_STATE_SUFFIX if client == "mobile" else "")
    verifier, challenge = pkce_pair()
    db.add(OAuthState(user_id=user.id, platform=f"mail_{provider}", state_hash=hash_token(state),
                      code_verifier_enc=token_encryptor().encrypt_str(verifier),
                      expires_at=datetime.now(UTC) + STATE_TTL))
    db.commit()
    return {"authorization_url": oauth.authorize_url(provider, creds, state, challenge), "provider": provider}


def complete_oauth(db: Session, provider: str, state: str, code: str) -> MailAccount:
    rec = db.scalar(select(OAuthState).where(OAuthState.state_hash == hash_token(state)))
    if rec is None or rec.platform != f"mail_{provider}" or rec.used_at is not None \
            or rec.expires_at < datetime.now(UTC):
        raise ValidationFailed("This sign-in link expired. Start connecting again.", code="invalid_oauth_state")
    rec.used_at = datetime.now(UTC)
    db.commit()  # single use, even if what follows fails
    user = db.get(User, rec.user_id)
    creds = app_credentials.get(db, rec.user_id, provider)
    if user is None or creds is None:
        raise ValidationFailed("Your OAuth app settings were removed. Add them again.", code="app_credentials_required")
    try:
        tokens = oauth.exchange_code(provider, creds, code, token_encryptor().decrypt_str(rec.code_verifier_enc or ""))
        who = oauth.identity(provider, tokens)
    except oauth.MailAuthError as exc:
        raise ValidationFailed(exc.message, code=f"mail_{exc.kind}") from exc
    if not oauth.can_send(provider, tokens):
        raise ValidationFailed("Sending permission wasn't granted. Connect again and allow RolePilot to send email.",
                               code="mail_consent")
    address = normalize(who.email, check_mx=False)
    acct, created = _upsert(db, user, provider, address)
    acct.display_name = who.name[:255]
    acct.scopes = tokens.scopes or oauth.scopes_for(provider)
    acct.token_reference = _store_secret(db, user.id, f"mail_token:{provider}", tokens.dumps(), acct.token_reference).id
    acct.status, acct.last_error, acct.last_verified_at = "connected", None, datetime.now(UTC)
    audit.record(db, user_id=user.id, event_type="mail.connected", resource_type="mail_account", resource_id=acct.id,
                 metadata={"provider": provider, "domain": _domain(address), "reconnected": not created})
    db.commit()
    return acct


def oauth_tokens(db: Session, acct: MailAccount) -> oauth.TokenSet:
    """Current tokens, refreshed and re-stored when expired. Raises ``MailAuthError``."""
    raw = _secret(db, acct)
    creds = app_credentials.get(db, acct.user_id, acct.provider)
    if raw is None:
        raise oauth.MailAuthError("expired", "This mailbox needs to be connected again.")
    if creds is None:
        raise oauth.MailAuthError("config", "Your OAuth app settings were removed. Add them again, then reconnect.")
    tokens = oauth.TokenSet.loads(raw)
    if tokens.expired:
        tokens = oauth.refresh(acct.provider, creds, tokens)
        _store_secret(db, acct.user_id, f"mail_token:{acct.provider}", tokens.dumps(), acct.token_reference)
    return tokens


# ---------------------------------------------------------------- lifecycle ---------------------------------
def test(db: Session, user: User, acct: MailAccount) -> MailAccount:
    """Sign in to the mailbox to check it still works. Sends nothing."""
    try:
        if acct.provider == "smtp":
            password = _secret(db, acct)
            if password is None:
                raise smtp.SMTPCheckError("auth", "The app password is missing. Add the mailbox again.")
            smtp.check(acct.smtp_host or "", acct.smtp_port or 587, acct.smtp_security or "starttls",
                       acct.smtp_username or acct.email_address, password)
        else:
            who = oauth.identity(acct.provider, oauth_tokens(db, acct))
            if normalize(who.email, check_mx=False).lower() != acct.email_address.lower():
                raise oauth.MailAuthError("config", f"This sign-in now belongs to {who.email}. Connect that mailbox "
                                          "separately.")
        acct.status, acct.last_error = "connected", None
    except (smtp.SMTPCheckError, oauth.MailAuthError) as exc:
        acct.status = "expired" if exc.kind in ("expired", "auth") else "error"
        acct.last_error = exc.message
    acct.last_verified_at = datetime.now(UTC)
    audit.record(db, user_id=user.id, event_type="mail.tested", resource_type="mail_account", resource_id=acct.id,
                 metadata={"provider": acct.provider, "status": acct.status})
    db.commit()
    return acct


def set_default(db: Session, user: User, acct: MailAccount) -> MailAccount:
    for other in list_accounts(db, user):
        other.is_default = other.id == acct.id
    db.commit()
    return acct


def disconnect(db: Session, user: User, acct: MailAccount) -> dict[str, Any]:
    revoked = False
    if acct.provider != "smtp" and (raw := _secret(db, acct)):
        revoked = oauth.revoke(acct.provider, oauth.TokenSet.loads(raw))
    if acct.token_reference and (rec := db.get(SecretRecord, acct.token_reference)):
        db.delete(rec)
    was_default = acct.is_default
    audit.record(db, user_id=user.id, event_type="mail.disconnected", resource_type="mail_account",
                 resource_id=acct.id, metadata={"provider": acct.provider, "revoked_at_provider": revoked})
    db.delete(acct)
    db.flush()
    if was_default and (nxt := next(iter(list_accounts(db, user)), None)):
        nxt.is_default = True
    db.commit()
    note = {"gmail": "Google access was revoked." if revoked else "Also remove RolePilot's access at "
                     "https://myaccount.google.com/permissions.",
            "microsoft": "To remove RolePilot's access completely, also remove the app at "
                         "https://account.microsoft.com/privacy/app-access (or myapps.microsoft.com for work accounts).",
            "smtp": "The app password was deleted from RolePilot. You can also delete it in your email account."}
    return {"message": f"Disconnected. {note[acct.provider]}",
            "revoked_at_provider": revoked}


def get_owned(db: Session, user: User, account_id: Any) -> MailAccount:
    acct = db.get(MailAccount, account_id)
    if acct is None or acct.user_id != user.id:
        raise NotFoundError("Mailbox not found")
    return acct

