from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.common import ORM


class MailAccountOut(ORM):
    """A connected mailbox. Credentials are never included."""

    id: uuid.UUID
    provider: str  # gmail | microsoft | smtp
    email_address: str
    display_name: str
    smtp_host: str | None
    smtp_port: int | None
    smtp_security: str | None
    status: str  # connected | expired | revoked | error
    is_default: bool
    last_verified_at: datetime | None
    last_error: str | None
    created_at: datetime


class MailAppOut(BaseModel):
    configured: bool
    client_id_hint: str | None
    tenant: str | None


class MailAccountsOut(BaseModel):
    accounts: list[MailAccountOut]
    applicant_email: str | None  # the contact email on the CV (Applicant details), for the mismatch notice
    apps: dict[str, MailAppOut]  # gmail / microsoft: the user's own OAuth app


class MailAppIn(BaseModel):
    client_id: str = Field(min_length=1, max_length=255)
    client_secret: str = Field(min_length=1, max_length=512)
    tenant: str | None = Field(default=None, max_length=100)  # Microsoft only; default "common"


class SmtpAccountIn(BaseModel):
    email_address: str = Field(max_length=320)
    display_name: str | None = Field(default=None, max_length=255)
    host: str = Field(max_length=253)
    port: int = Field(ge=1, le=65535)
    security: str = Field(pattern="^(starttls|ssl)$")
    username: str | None = Field(default=None, max_length=320)  # defaults to the email address
    password: str = Field(min_length=1, max_length=512)  # the app password; stored encrypted, never returned


class SetupGuideOut(BaseModel):
    recommended: str
    smtp: dict[str, Any]
    gmail: dict[str, Any]
    microsoft: dict[str, Any]


class OAuthStartOut(BaseModel):
    authorization_url: str
    provider: str


class EmailDraftOut(BaseModel):
    from_address: str
    from_name: str
    to_address: str
    subject: str
    subject_is_default: bool
    body: str
    attachment_name: str
    provider: str


class EmailPreviewOut(BaseModel):
    available: bool
    reason: str | None  # why email mode isn't available (then the application uses manual handoff)
    email: EmailDraftOut | None


class EmailOutcomeIn(BaseModel):
    sent: bool  # True: it's in my Sent folder. False: it isn't — let me send again after reviewing.


class SentEmailOut(ORM):
    id: uuid.UUID
    application_id: uuid.UUID | None
    provider: str
    from_address: str
    to_address: str
    subject: str
    attachment_name: str
    attachment_size: int
    status: str  # sending | sent | failed | unclear
    error: str | None
    created_at: datetime
    sent_at: datetime | None
    employer: str | None = None
    role: str | None = None
    origin: str | None = None  # discovered | pasted_link


class SentEmailDetailOut(SentEmailOut):
    body: str
    message_id: str


class DisconnectOut(BaseModel):
    message: str
    revoked_at_provider: bool
