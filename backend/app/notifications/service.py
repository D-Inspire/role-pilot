"""Notifications: in-app records + optional push (FCM) and email delivery (§B.7.3, MOB-006).

Rules:
* Deduplicated by ``(user_id, dedup_key)`` — repeated runs never notify twice.
* Push/email payloads carry only ids and short labels — never CV content, tokens,
  answers or conversation text.
* Delivery failures are recorded on the notification and never break the caller.
"""

from __future__ import annotations

import json
import logging
import smtplib
import time
import uuid
from email.message import EmailMessage
from typing import Any

import httpx
import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import log_event
from app.core.security import token_encryptor
from app.models.publishing import SecretRecord
from app.models.system import DeviceToken, Notification
from app.models.user import User

logger = logging.getLogger(__name__)

PUSH_TYPES_DEFAULT = {"job_match", "package_ready", "deadline", "source_failure", "publishing_failure",
                      "application_outcome", "approval_needed"}


def notify(
    db: Session,
    user_id: uuid.UUID | None,
    type_: str,
    title: str,
    body: str = "",
    *,
    dedup_key: str,
    resource_type: str | None = None,
    resource_id: str | uuid.UUID | None = None,
    item_status: str = "new",
    severity: str = "info",
    deep_link: str | None = None,
) -> Notification | None:
    if user_id is None:
        return None
    existing = db.scalar(
        select(Notification).where(Notification.user_id == user_id, Notification.dedup_key == dedup_key)
    )
    if existing:
        return None
    n = Notification(
        user_id=user_id,
        type=type_,
        title=title[:255],
        body=body[:2000],
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id else None,
        item_status=item_status,
        severity=severity,
        dedup_key=dedup_key[:255],
        deep_link=deep_link,
    )
    nested = db.begin_nested()
    try:
        db.add(n)
        db.flush()
        nested.commit()
    except Exception:
        nested.rollback()
        return None
    _deliver(db, n)
    return n


def _deliver(db: Session, n: Notification) -> None:
    user = db.get(User, n.user_id)
    if not user:
        return
    prefs: dict[str, Any] = user.notification_preferences or {}
    status: dict[str, Any] = {"in_app": "delivered"}
    push_types = set(prefs.get("push_types", PUSH_TYPES_DEFAULT))
    if prefs.get("push_enabled", True) and n.type in push_types:
        status["push"] = _send_push(db, n)
    if prefs.get("email_enabled", False) and n.severity in ("warning", "critical") or (
        prefs.get("email_enabled", False) and n.type in set(prefs.get("email_types", []))
    ):
        status["email"] = _send_email(user, n)
    n.channel_status = status


def push_payload(n: Notification) -> dict[str, str]:
    """The only fields that leave the server in a push notification."""
    return {
        "notification_id": str(n.id),
        "type": n.type,
        "title": n.title[:80],
        "resource_type": n.resource_type or "",
        "resource_id": n.resource_id or "",
        "deep_link": n.deep_link or "",
        "item_status": n.item_status,
    }


def _send_push(db: Session, n: Notification) -> str:
    s = get_settings()
    tokens = db.scalars(
        select(DeviceToken).where(DeviceToken.user_id == n.user_id, DeviceToken.revoked_at.is_(None))
    ).all()
    if not tokens:
        return "no_devices"
    if not (s.fcm_project_id and s.fcm_service_account_json):
        return "not_configured"
    try:
        access_token = _fcm_access_token()
    except Exception as exc:
        log_event(logger, "fcm auth failed", logging.WARNING, error=type(exc).__name__)
        return "failed"
    sent = 0
    for t in tokens:
        if not t.token_reference:
            continue
        rec = db.get(SecretRecord, t.token_reference)
        if not rec:
            continue
        device_token = token_encryptor().decrypt_str(rec.ciphertext)
        payload = push_payload(n)
        message = {
            "message": {
                "token": device_token,
                "notification": {"title": payload["title"], "body": _push_label(n.type)},
                "data": payload,
            }
        }
        try:
            r = httpx.post(
                f"https://fcm.googleapis.com/v1/projects/{s.fcm_project_id}/messages:send",
                json=message,
                headers={"Authorization": f"Bearer {access_token}"},
                timeout=10,
            )
            if r.status_code == 200:
                sent += 1
        except httpx.HTTPError:
            continue
    return f"sent:{sent}"


def _push_label(type_: str) -> str:
    return {
        "job_match": "New high-fit role",
        "package_ready": "Application package ready for review",
        "deadline": "Deadline approaching",
        "source_failure": "A job source needs attention",
        "publishing_failure": "A post failed to publish",
        "application_outcome": "Application status updated",
        "approval_needed": "A draft is waiting for approval",
    }.get(type_, "RolePilot update")


def _fcm_access_token() -> str:
    s = get_settings()
    assert s.fcm_service_account_json is not None
    sa = json.loads(s.fcm_service_account_json.get_secret_value())
    now = int(time.time())
    assertion = jwt.encode(
        {
            "iss": sa["client_email"],
            "scope": "https://www.googleapis.com/auth/firebase.messaging",
            "aud": "https://oauth2.googleapis.com/token",
            "iat": now,
            "exp": now + 3600,
        },
        sa["private_key"],
        algorithm="RS256",
    )
    r = httpx.post(
        "https://oauth2.googleapis.com/token",
        data={"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": assertion},
        timeout=10,
    )
    r.raise_for_status()
    return str(r.json()["access_token"])


def _send_email(user: User, n: Notification) -> str:
    link = f"{get_settings().web_base_url}{n.deep_link or '/notifications'}"
    return send_email(user.email, f"RolePilot: {n.title[:120]}", f"{_push_label(n.type)}\n\nOpen RolePilot to review: {link}\n")


def send_email(to: str, subject: str, body: str) -> str:
    """Plain-text email over SMTP; returns ``sent`` | ``failed`` | ``not_configured``."""
    s = get_settings()
    if not s.smtp_host:
        return "not_configured"
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = s.smtp_from
    msg["To"] = to
    msg.set_content(body)
    try:
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=10) as smtp:
            smtp.starttls()
            if s.smtp_username and s.smtp_password:
                smtp.login(s.smtp_username, s.smtp_password.get_secret_value())
            smtp.send_message(msg)
        return "sent"
    except (OSError, smtplib.SMTPException) as exc:
        log_event(logger, "email send failed", logging.WARNING, error=type(exc).__name__, smtp_host=s.smtp_host)
        return "failed"
