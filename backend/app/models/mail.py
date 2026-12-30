from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.core.db import Base, Timestamps, UUIDPk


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
