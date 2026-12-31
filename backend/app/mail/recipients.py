"""Who to email an application to (MAIL-001…004).

Addresses are found by **pattern matching only** — never chosen by a model — and job text is untrusted data, so an
address in it is just a *candidate* the user may pick (JOB-022). Every address is validated (syntax, no header
characters, optionally a DNS MX check) and comes with risk signals the user sees before choosing.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any
from urllib.parse import unquote, urlparse

from email_validator import EmailNotValidError, validate_email

from app.core.config import get_settings
from app.core.errors import ValidationFailed

_EMAIL = re.compile(r"(?<![\w.+-])([A-Za-z0-9][A-Za-z0-9._%+-]{0,63}@[A-Za-z0-9](?:[A-Za-z0-9-]{0,62}\.)+[A-Za-z]{2,24})"
                    r"(?![\w-])")
# "jobs [at] acme [dot] com" / "jobs(at)acme(dot)com" — written that way to dodge spam bots.
_OBFUSCATED = re.compile(r"(?<![\w.+-])([A-Za-z0-9][A-Za-z0-9._+-]{0,63})\s*[\[({]\s*at\s*[\])}]\s*"
                         r"((?:[A-Za-z0-9-]{1,63}\s*[\[({]\s*dot\s*[\])}]\s*)+[A-Za-z]{2,24})\b", re.I)
_DOT = re.compile(r"\s*[\[({]\s*dot\s*[\])}]\s*", re.I)
_NOT_A_DOMAIN = re.compile(r"\.(png|jpe?g|gif|svg|webp|css|js)$", re.I)  # "logo@2x.png"
NO_REPLY = re.compile(r"^(no-?reply|do-?not-?reply|mailer-daemon|bounces?)([+.-].*)?$", re.I)
ROLE_LOCALS = {"jobs", "careers", "hr", "recruiting", "recruitment", "talent", "hiring", "apply", "people", "info"}
FREE_MAIL = {"gmail.com", "googlemail.com", "yahoo.com", "ymail.com", "outlook.com", "hotmail.com", "live.com",
             "msn.com", "aol.com", "icloud.com", "me.com", "proton.me", "protonmail.com", "gmx.com", "gmx.net",
             "mail.com", "yandex.com", "yandex.ru", "mail.ru", "zoho.com", "qq.com", "163.com"}
_SECOND_LEVEL = {"co", "com", "org", "net", "ac", "gov", "edu", "ltd", "plc"}
MAX_CANDIDATES = 10


@dataclass
class Signal:
    code: str
    severity: str  # info | warning | high
    detail: str


@dataclass
class Candidate:
    email: str
    source: str  # source_field (the job's apply link) | extracted (found in the job text)
    excerpt: str = ""
    obfuscated: bool = False
    signals: list[Signal] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def registrable(domain: str | None) -> str:
    """acme.co.uk ← careers.acme.co.uk; acme.com ← jobs.eu.acme.com (good enough for "same organisation")."""
    parts = (domain or "").lower().strip(".").split(".")
    if len(parts) >= 3 and parts[-2] in _SECOND_LEVEL and len(parts[-1]) == 2:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def normalize(address: str, *, check_mx: bool | None = None) -> str:
    """Validate and normalise one address, or raise ``ValidationFailed`` with a user-facing reason."""
    raw = (address or "").strip()
    if not raw or any(ch in raw for ch in "\r\n\t\0,;<>\"'") or len(raw) > 320:
        raise ValidationFailed("Enter a single email address, like jobs@company.com", code="invalid_recipient")
    mx = get_settings().mail_check_mx if check_mx is None else check_mx
    try:
        info = validate_email(raw, check_deliverability=False)
    except EmailNotValidError as exc:
        raise ValidationFailed(f"That isn't a valid email address: {exc}", code="invalid_recipient") from exc
    if NO_REPLY.match(info.local_part):  # before the DNS lookup: the clearer reason, and no network call
        raise ValidationFailed("That's a no-reply address; the employer wouldn't receive your application",
                               code="no_reply_recipient")
    if mx:
        try:
            validate_email(raw, check_deliverability=True)
        except EmailNotValidError as exc:
            raise ValidationFailed(f"That email address can't receive mail: {exc}", code="invalid_recipient") from exc
    return f"{info.local_part}@{info.domain.lower()}"


def _excerpt(text: str, start: int, end: int) -> str:
    snippet = text[max(0, start - 80): end + 80].replace("\n", " ")
    return re.sub(r"\s+", " ", snippet).strip()[:220]


def find_candidates(description: str, apply_url: str | None) -> list[Candidate]:
    """Every plausible contact address, the job's own apply link first. Pure pattern matching."""
    found: dict[str, Candidate] = {}

    def add(email: str, source: str, excerpt: str = "", obfuscated: bool = False) -> None:
        email = email.strip().strip(".")
        domain = email.rpartition("@")[2]
        if _NOT_A_DOMAIN.search(domain) or NO_REPLY.match(email.partition("@")[0]):
            return
        key = email.lower()
        if key not in found and len(found) < MAX_CANDIDATES:
            found[key] = Candidate(email=f"{email.partition('@')[0]}@{domain.lower()}", source=source,
                                   excerpt=excerpt, obfuscated=obfuscated)

    if apply_url and apply_url.lower().startswith("mailto:"):
        addr = unquote(urlparse(apply_url).path).split("?")[0]
        if _EMAIL.fullmatch(addr):
            add(addr, "source_field", "The job's apply link is an email address.")
    text = description or ""
    for m in _EMAIL.finditer(text):
        add(m.group(1), "extracted", _excerpt(text, m.start(), m.end()))
    for m in _OBFUSCATED.finditer(text):
        add(f"{m.group(1)}@{_DOT.sub('.', m.group(2))}", "extracted", _excerpt(text, m.start(), m.end()), True)
    return list(found.values())


def best_candidate(candidates: list[Candidate]) -> Candidate | None:
    """The address worth storing on the listing: the apply link, else a hiring-style mailbox, else the only one."""
    if not candidates:
        return None
    for c in candidates:
        if c.source == "source_field":
            return c
    roles = [c for c in candidates if c.email.partition("@")[0].lower() in ROLE_LOCALS]
    if roles:
        return roles[0]
    return candidates[0] if len(candidates) == 1 else None


def signals(email: str, *, employer_name: str, employer_domain: str | None, other_domains: list[str | None],
            listing_risk: str, in_job_text: bool) -> list[Signal]:
    """What the user should know before choosing this address (MAIL-004). Never blocks on its own."""
    out: list[Signal] = []
    domain = email.rpartition("@")[2].lower()
    org = registrable(domain)
    known = {registrable(d) for d in [employer_domain, *other_domains] if d}
    known.discard("")
    if domain in FREE_MAIL:
        out.append(Signal("free_mail", "warning", f"This is a personal {domain} address, not a company one. Small "
                          "employers do this, but it's also common in scams — check it's really them."))
    elif known and org not in known:
        out.append(Signal("domain_mismatch", "warning", f"{domain} doesn't match the employer's website "
                          f"({', '.join(sorted(known))}). Make sure it belongs to {employer_name}."))
    if listing_risk == "high":
        out.append(Signal("listing_high_risk", "high", "This listing has strong scam warning signs. Don't send your "
                          "CV until you've verified the employer independently."))
    if not in_job_text:
        out.append(Signal("not_in_job_post", "info", "This address isn't in the job post — double-check it."))
    return out
