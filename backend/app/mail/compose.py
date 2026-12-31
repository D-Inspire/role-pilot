"""The exact application email (MAIL-008): cover letter as the body, the tailored CV attached as a PDF.

Everything the user confirms — sender, recipient, subject, body and the attachment bytes — is hashed into one
binding (MAIL-009), so any change between review and sending invalidates the confirmation. MIME is built with the
standard library's ``EmailMessage`` (never string concatenation) and header values are checked for CR/LF.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formataddr, formatdate

from app.core.errors import ValidationFailed

MAX_SUBJECT = 200
MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024
_HEADER_BAD = re.compile(r"[\r\n\0]")


@dataclass
class Draft:
    from_address: str
    from_name: str
    to_address: str
    subject: str
    body: str
    attachment_name: str
    attachment: bytes

    @property
    def attachment_hash(self) -> str:
        return hashlib.sha256(self.attachment).hexdigest()

    def binding_hash(self, account_id: str) -> str:
        """What a confirmation is bound to. Any change → a different hash → the confirmation no longer applies."""
        parts = [account_id, self.from_address.lower(), self.to_address.lower(), self.subject,
                 hashlib.sha256(self.body.encode()).hexdigest(), self.attachment_hash, self.attachment_name]
        return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()


def clean_subject(subject: str) -> str:
    s = re.sub(r"[\s\0]+", " ", subject or "").strip()  # line breaks become spaces: no header injection
    if not s:
        raise ValidationFailed("The subject can't be empty", code="invalid_subject")
    return s[:MAX_SUBJECT]


def default_subject(job_title: str, full_name: str | None) -> str:
    return clean_subject(f"Application for {job_title}" + (f" — {full_name}" if full_name else ""))


def letter_body(cover_letter: str) -> str:
    """The letter from its greeting on — the PDF's letterhead and date don't belong in an email."""
    text = cover_letter.strip()
    m = re.search(r"^(Dear|Hello|Hi|To whom)\b", text, flags=re.I | re.M)
    return text[m.start():].strip() if m else text


def signature(facts: dict[str, str]) -> str:
    lines = [facts.get("full_name", "")]
    lines.append(" · ".join(v for k in ("email", "phone") if (v := facts.get(k, "").strip())))
    lines += [v for k in ("linkedin_url", "portfolio_url", "github_url") if (v := facts.get(k, "").strip())]
    lines = [ln for ln in lines if ln.strip()]
    return ("--\n" + "\n".join(lines)) if lines else ""


def body_text(cover_letter: str, facts: dict[str, str]) -> str:
    sig = signature(facts)
    return letter_body(cover_letter) + (f"\n\n{sig}" if sig else "") + "\n"


def message_id(idempotency_key: str, sender_domain: str) -> str:
    """Deterministic, so a retried send is recognisably the same email (MAIL-011)."""
    safe = re.sub(r"[^A-Za-z0-9._-]", "", idempotency_key)[:120] or "application"
    return f"<rp.{safe}@{sender_domain}>"


def build(draft: Draft, msg_id: str) -> EmailMessage:
    for value in (draft.from_address, draft.to_address, draft.subject, draft.from_name, draft.attachment_name):
        if _HEADER_BAD.search(value):
            raise ValidationFailed("Email headers can't contain line breaks", code="invalid_header")
    if len(draft.attachment) > MAX_ATTACHMENT_BYTES:
        raise ValidationFailed("The CV attachment is larger than 10 MB", code="attachment_too_large")
    msg = EmailMessage()
    msg["From"] = formataddr((draft.from_name, draft.from_address)) if draft.from_name else draft.from_address
    msg["To"] = draft.to_address
    msg["Reply-To"] = draft.from_address
    msg["Subject"] = draft.subject
    msg["Date"] = formatdate(localtime=False, usegmt=True)
    msg["Message-ID"] = msg_id
    msg.set_content(draft.body)
    msg.add_attachment(draft.attachment, maintype="application", subtype="pdf", filename=draft.attachment_name)
    return msg
