"""Authentication (FR-001), settings (FR-002/005/006) and device registration."""

from __future__ import annotations

import hmac
import uuid
from datetime import UTC, datetime, timedelta
from urllib.parse import quote
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import jwt
from fastapi import APIRouter, Cookie, Request, Response
from sqlalchemy import func, select

from app.core import audit, ratelimit
from app.core.config import get_settings
from app.core.deps import DB, CurrentUser
from app.core.errors import AuthError, PermissionDeniedError, ValidationFailed
from app.core.security import (
    create_access_token,
    create_signed_token,
    decode_token,
    hash_password,
    hash_token,
    new_refresh_token,
    token_encryptor,
    verify_password,
)
from app.models.publishing import SecretRecord
from app.models.system import DeviceToken
from app.models.user import AuthSession, User
from app.research.scoring import validate_weights
from app.schemas.common import (
    ChangePasswordIn,
    DeviceTokenIn,
    ForgotPasswordIn,
    ForgotPasswordOut,
    LoginIn,
    Message,
    RefreshIn,
    RegisterIn,
    ResetPasswordIn,
    SettingsIn,
    TokenOut,
    UserOut,
)

router = APIRouter(tags=["auth"])
REFRESH_COOKIE = "rp_refresh"
RESET_PURPOSE = "password_reset"
RESET_TTL_SECONDS = 30 * 60
FORGOT_REPLY = "If an account exists for that email, a password reset link is on its way. It expires in 30 minutes."


def _issue(db: DB, user: User, response: Response, client: str, user_agent: str | None) -> TokenOut:
    s = get_settings()
    refresh = new_refresh_token()
    now = datetime.now(UTC)
    sess = AuthSession(user_id=user.id, refresh_token_hash=hash_token(refresh), client=client,
                       user_agent=(user_agent or "")[:255], created_at=now,
                       expires_at=now + timedelta(days=s.refresh_token_ttl_days))
    db.add(sess)
    db.flush()
    access = create_access_token(user.id, sess.id)
    if client == "web":
        response.set_cookie(REFRESH_COOKIE, refresh, httponly=True, secure=s.cookie_secure, samesite="strict",
                            max_age=s.refresh_token_ttl_days * 86400, path=f"{s.api_prefix}/auth")
    db.commit()
    # Web clients get the refresh token only as an httpOnly cookie (never readable by page JS);
    # mobile clients receive it in the body and keep it in the OS keystore.
    return TokenOut(access_token=access, refresh_token="" if client == "web" else refresh,
                    expires_in=s.access_token_ttl_minutes * 60)


@router.post("/auth/register", response_model=UserOut, status_code=201)
def register(body: RegisterIn, db: DB, request: Request) -> User:
    ratelimit.check(f"register:{request.client.host if request.client else 'x'}", 5, 3600)
    s = get_settings()
    existing_users = db.scalar(select(func.count()).select_from(User)) or 0
    if existing_users > 0 and not s.allow_registration:
        raise PermissionDeniedError("Registration is closed")
    if db.scalar(select(User).where(func.lower(User.email) == body.email.lower())):
        raise ValidationFailed("An account with this email already exists", code="email_taken")
    try:
        ZoneInfo(body.timezone)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValidationFailed("Unknown timezone") from exc
    user = User(email=body.email.lower(), password_hash=hash_password(body.password), display_name=body.display_name,
                timezone=body.timezone, is_admin=existing_users == 0,
                integration_settings={p: {"enabled": True, "paused": False} for p in ("linkedin", "facebook", "x")})
    db.add(user)
    db.flush()
    from app.policy.publishing_rules import get_policy

    get_policy(db, user)  # auto-publish disabled by default
    audit.record(db, user_id=user.id, event_type="auth.registered", resource_type="user", resource_id=user.id)
    db.commit()
    return user


@router.post("/auth/login", response_model=TokenOut)
def login(body: LoginIn, db: DB, request: Request, response: Response) -> TokenOut:
    ip = request.client.host if request.client else "x"
    ratelimit.check(f"login:{ip}:{body.email.lower()}", 5, 60)
    user = db.scalar(select(User).where(func.lower(User.email) == body.email.lower()))
    if user is None or not verify_password(body.password, user.password_hash) or not user.is_active:
        audit.record(db, user_id=user.id if user else None, event_type="auth.login_failed", resource_type="user",
                     metadata={"ip": ip})
        db.commit()
        raise AuthError("Invalid email or password")
    audit.record(db, user_id=user.id, event_type="auth.login", resource_type="user", resource_id=user.id,
                 metadata={"client": body.client})
    return _issue(db, user, response, body.client, request.headers.get("user-agent"))


@router.post("/auth/refresh", response_model=TokenOut)
def refresh(db: DB, request: Request, response: Response, body: RefreshIn | None = None,
            rp_refresh: str | None = Cookie(default=None)) -> TokenOut:
    token = (body.refresh_token if body else None) or rp_refresh
    if not token:
        raise AuthError("Refresh token required")
    sess = db.scalar(select(AuthSession).where(AuthSession.refresh_token_hash == hash_token(token)))
    now = datetime.now(UTC)
    if sess is None or sess.revoked_at or sess.expires_at < now:
        if sess is not None and sess.revoked_at:
            # Reuse of a rotated token → possible theft: revoke every session of that user.
            for other in db.scalars(select(AuthSession).where(AuthSession.user_id == sess.user_id,
                                                              AuthSession.revoked_at.is_(None))):
                other.revoked_at = now
            db.commit()
        raise AuthError("Session expired — please sign in again")
    user = db.get(User, sess.user_id)
    if user is None or not user.is_active:
        raise AuthError("User inactive")
    sess.revoked_at = now  # rotate
    return _issue(db, user, response, sess.client, request.headers.get("user-agent"))


@router.post("/auth/logout", response_model=Message)
def logout(db: DB, user: CurrentUser, request: Request, response: Response) -> Message:
    auth = request.headers.get("authorization", "")
    payload = decode_token(auth[7:], "access")
    sess = db.get(AuthSession, uuid.UUID(payload["sid"]))
    if sess:
        sess.revoked_at = datetime.now(UTC)
    response.delete_cookie(REFRESH_COOKIE, path=f"{get_settings().api_prefix}/auth")
    audit.record(db, user_id=user.id, event_type="auth.logout", resource_type="user", resource_id=user.id)
    db.commit()
    return Message(message="Signed out")


def _password_fingerprint(user: User) -> str:
    """Binds a reset token to the current password hash, so any password change spends it (single use)."""
    return hash_token(f"pwreset:{user.id}:{user.password_hash}")[:32]


def _revoke_sessions(db: DB, user: User, keep: uuid.UUID | None = None) -> None:
    now = datetime.now(UTC)
    for sess in db.scalars(select(AuthSession).where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))):
        if sess.id != keep:
            sess.revoked_at = now


@router.post("/auth/password/forgot", response_model=ForgotPasswordOut)
def forgot_password(body: ForgotPasswordIn, db: DB, request: Request) -> ForgotPasswordOut:
    from app.notifications.service import send_email

    ip = request.client.host if request.client else "x"
    ratelimit.check(f"pwforgot:{ip}", 10, 3600)
    ratelimit.check(f"pwforgot:{body.email.lower()}", 3, 3600)
    s = get_settings()
    user = db.scalar(select(User).where(func.lower(User.email) == body.email.lower()))
    # Same reply whether or not the account exists, so this can't be used to discover registered emails.
    if user is None or not user.is_active:
        return ForgotPasswordOut(message=FORGOT_REPLY)
    token = create_signed_token(RESET_PURPOSE, str(user.id), RESET_TTL_SECONDS,
                                extra={"pwf": _password_fingerprint(user)})
    link = f"{s.web_base_url}/reset-password?token={quote(token)}"
    status = send_email(user.email, "Reset your RolePilot password",
                        "Someone (hopefully you) asked to reset your RolePilot password.\n\n"
                        f"Choose a new password here (the link expires in 30 minutes):\n{link}\n\n"
                        "If you didn't ask for this, ignore this email — your password stays the same.\n")
    audit.record(db, user_id=user.id, event_type="auth.password_reset_requested", resource_type="user",
                 resource_id=user.id, metadata={"email_status": status})
    db.commit()
    dev = status == "not_configured" and s.environment in ("development", "test")
    return ForgotPasswordOut(message=FORGOT_REPLY, dev_reset_token=token if dev else None)


@router.post("/auth/password/reset", response_model=Message)
def reset_password(body: ResetPasswordIn, db: DB, request: Request) -> Message:
    ratelimit.check(f"pwreset:{request.client.host if request.client else 'x'}", 10, 900)
    invalid = ValidationFailed("This reset link is invalid or has expired. Request a new one.", code="invalid_reset_token")
    try:
        payload = decode_token(body.token, RESET_PURPOSE)
        user = db.get(User, uuid.UUID(str(payload["sub"])))
    except (jwt.InvalidTokenError, KeyError, ValueError) as exc:
        raise invalid from exc
    if user is None or not user.is_active or not hmac.compare_digest(str(payload.get("pwf", "")),
                                                                      _password_fingerprint(user)):
        raise invalid
    user.password_hash = hash_password(body.new_password)
    _revoke_sessions(db, user)
    audit.record(db, user_id=user.id, event_type="auth.password_reset", resource_type="user", resource_id=user.id)
    db.commit()
    return Message(message="Password updated. Sign in with your new password.")


@router.post("/auth/password/change", response_model=Message)
def change_password(body: ChangePasswordIn, db: DB, user: CurrentUser, request: Request) -> Message:
    ratelimit.check(f"pwchange:{user.id}", 5, 900)
    # 422 rather than 401: a wrong current password must not look like an expired session to clients.
    if not verify_password(body.current_password, user.password_hash):
        audit.record(db, user_id=user.id, event_type="auth.password_change_failed", resource_type="user",
                     resource_id=user.id)
        db.commit()
        raise ValidationFailed("Your current password is incorrect", code="wrong_password")
    if body.new_password == body.current_password:
        raise ValidationFailed("Choose a password different from your current one", code="password_unchanged")
    user.password_hash = hash_password(body.new_password)
    payload = decode_token(request.headers.get("authorization", "")[7:], "access")
    _revoke_sessions(db, user, keep=uuid.UUID(payload["sid"]))
    audit.record(db, user_id=user.id, event_type="auth.password_changed", resource_type="user", resource_id=user.id)
    db.commit()
    return Message(message="Password changed. You've been signed out on your other devices.")


@router.get("/auth/me", response_model=UserOut)
def me(user: CurrentUser) -> User:
    return user


@router.get("/settings", response_model=UserOut)
def get_settings_route(user: CurrentUser) -> User:
    return user


@router.patch("/settings", response_model=UserOut)
def update_settings(body: SettingsIn, db: DB, user: CurrentUser) -> User:
    data = body.model_dump(exclude_unset=True)
    if "timezone" in data:
        try:
            ZoneInfo(data["timezone"])
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValidationFailed("Unknown timezone") from exc
    if "topic_score_weights" in data and data["topic_score_weights"] is not None:
        data["topic_score_weights"] = validate_weights(data["topic_score_weights"])
    if "integration_settings" in data:
        merged = dict(user.integration_settings or {})
        for platform, cfg in (data["integration_settings"] or {}).items():
            if platform not in ("linkedin", "facebook", "x"):
                raise ValidationFailed(f"Unknown integration '{platform}'")
            merged[platform] = {**merged.get(platform, {}), **{k: bool(v) for k, v in cfg.items()
                                                               if k in ("enabled", "paused")}}
        data["integration_settings"] = merged
    for k, v in data.items():
        setattr(user, k, v)
    audit.record(db, user_id=user.id, event_type="settings.updated", resource_type="user", resource_id=user.id,
                 metadata={"fields": sorted(data)})
    db.commit()
    return user


@router.post("/devices", response_model=Message, status_code=201)
def register_device(body: DeviceTokenIn, db: DB, user: CurrentUser) -> Message:
    th = hash_token(body.token)
    existing = db.scalar(select(DeviceToken).where(DeviceToken.user_id == user.id, DeviceToken.token_hash == th))
    if existing is None:
        rec = SecretRecord(user_id=user.id, purpose="push_token", ciphertext=token_encryptor().encrypt_str(body.token))
        db.add(rec)
        db.flush()
        db.add(DeviceToken(user_id=user.id, platform=body.platform, token_hash=th, token_reference=rec.id))
    elif existing.revoked_at:
        existing.revoked_at = None
    db.commit()
    return Message(message="Device registered for notifications")


@router.delete("/devices", response_model=Message)
def unregister_devices(db: DB, user: CurrentUser) -> Message:
    for d in db.scalars(select(DeviceToken).where(DeviceToken.user_id == user.id, DeviceToken.revoked_at.is_(None))):
        d.revoked_at = datetime.now(UTC)
    db.commit()
    return Message(message="Push notifications disabled for all devices")
