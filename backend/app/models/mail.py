from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.core.db import Base, EncryptedText, Timestamps, UUIDPk, utcnow


class MailAccount(UUIDPk, Timestamps, Base):
    """A mailbox the user connected to send applications from (PRD v1.2 MAIL-005/006).

    Credentials live encrypted in ``secret_records`` (``token_reference``) and belong to this user only — OAuth
    tokens for Gmail/Microsoft (via the user's own OAuth app), or an app password for SMTP. Never returned by the API.
    """

    __tablename__ = "mail_accounts"
    __table_args__ = (
        UniqueConstraint("user_id", "provider", "email_address"),
        CheckConstraint("provider IN ('gmail','microsoft','smtp')", name="provider"),
        CheckConstraint("status IN ('connected','expired','revoked','error')", name="status"),
        CheckConstraint("smtp_security IS NULL OR smtp_security IN ('starttls','ssl')", name="smtp_security"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    provider: Mapped[str] = mapped_column(String(20))
    email_address: Mapped[str] = mapped_column(String(320))
    display_name: Mapped[str] = mapped_column(String(255), default="")
    token_reference: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("secret_records.id", ondelete="SET NULL"), default=None
    )
    smtp_host: Mapped[str | None] = mapped_column(String(255), default=None)
    smtp_port: Mapped[int | None] = mapped_column(Integer, default=None)
    smtp_security: Mapped[str | None] = mapped_column(String(10), default=None)
    smtp_username: Mapped[str | None] = mapped_column(String(320), default=None)
    scopes: Mapped[list[Any]] = mapped_column(default=list)
    status: Mapped[str] = mapped_column(String(20), default="connected")
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    last_verified_at: Mapped[datetime | None] = mapped_column(default=None)
    last_error: Mapped[str | None] = mapped_column(Text, default=None)


class SentEmail(UUIDPk, Base):
    """An application email RolePilot sent (or tried to) for the user — the Sent messages view (MAIL-017/018).

    This is the user's own record of exactly what went out, encrypted at rest and visible only to them; it is not a
    log. The attached CV is kept as an encrypted file (``attachment_storage_ref``).
    """

    __tablename__ = "sent_emails"
    __table_args__ = (
        CheckConstraint("status IN ('sending','sent','failed','unclear')", name="status"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    application_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("applications.id", ondelete="SET NULL"), default=None, index=True
    )
    mail_account_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("mail_accounts.id", ondelete="SET NULL"), default=None
    )
    provider: Mapped[str] = mapped_column(String(20))
    from_address: Mapped[str] = mapped_column(String(320))
    to_address: Mapped[str] = mapped_column(EncryptedText)
    recipient_domain: Mapped[str] = mapped_column(String(255))
    subject: Mapped[str] = mapped_column(EncryptedText)
    body: Mapped[str] = mapped_column(EncryptedText)
    attachment_name: Mapped[str] = mapped_column(String(255), default="")
    attachment_storage_ref: Mapped[str | None] = mapped_column(String(512), default=None)
    attachment_hash: Mapped[str] = mapped_column(String(64), default="")
    attachment_size: Mapped[int] = mapped_column(Integer, default=0)
    message_id: Mapped[str] = mapped_column(String(255))
    provider_message_id: Mapped[str | None] = mapped_column(String(255), default=None)
    status: Mapped[str] = mapped_column(String(20), default="sending")
    error: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(default=utcnow, index=True)
    sent_at: Mapped[datetime | None] = mapped_column(default=None)
