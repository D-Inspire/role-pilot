"""SMTP with an app password (MAIL-005a). Encrypted connections only; nothing is sent when testing.

The host is user-supplied, so it gets the same guard as pasted job links: standard mail-submission ports only and
every resolved address must be public — RolePilot can't be pointed at internal services.
"""

from __future__ import annotations

import smtplib
import socket
import ssl
from collections.abc import Callable
from typing import Any

from app.core.errors import ValidationFailed
from app.jobs.safe_fetch import _is_public_ip

ALLOWED_PORTS = {465: "ssl", 587: "starttls", 2525: "starttls"}
TIMEOUT = 15.0

# Test seams: tests swap in a fake SMTP class and skip DNS.
smtp_factory: Callable[..., Any] = smtplib.SMTP
smtp_ssl_factory: Callable[..., Any] = smtplib.SMTP_SSL
resolve_hosts = True


# Providers whose app passwords never contain spaces; they display them in groups ("abcd efgh ijkl mnop").
_SPACED_APP_PASSWORD_HOSTS = {"smtp.gmail.com", "smtp.googlemail.com", "smtp.mail.yahoo.com"}


def app_password(host: str, password: str) -> str:
    """The password as the server expects it: trimmed, and without the display spaces for known providers."""
    password = password.strip()
    return "".join(password.split()) if host in _SPACED_APP_PASSWORD_HOSTS else password


class SMTPCheckError(Exception):
    """kind: auth (wrong address or app password) | tls (no encryption) | network"""

    def __init__(self, kind: str, message: str) -> None:
        super().__init__(message)
        self.kind, self.message = kind, message


def validate_server(host: str, port: int, security: str) -> str:
    host = (host or "").strip().lower().rstrip(".")
    if not host or any(ch in host for ch in "/:@ \r\n") or len(host) > 253:
        raise ValidationFailed("Enter the SMTP server name only, like smtp.gmail.com", code="invalid_smtp_host")
    if port not in ALLOWED_PORTS:
        raise ValidationFailed("Use port 587 or 2525 (STARTTLS) or 465 (SSL)", code="invalid_smtp_port")
    if security not in ("starttls", "ssl") or (port == 465) != (security == "ssl"):
        raise ValidationFailed("Port 465 uses SSL; ports 587 and 2525 use STARTTLS", code="invalid_smtp_security")
    if host in ("localhost",) or host.endswith((".local", ".internal", ".localhost")):
        raise ValidationFailed("That server isn't reachable from RolePilot", code="invalid_smtp_host")
    if resolve_hosts:
        try:
            ips = {str(i[4][0]) for i in socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)}
        except socket.gaierror as exc:
            raise ValidationFailed("That SMTP server name doesn't exist", code="invalid_smtp_host") from exc
        if not ips or not all(_is_public_ip(ip) for ip in ips):
            raise ValidationFailed("That server isn't reachable from RolePilot", code="invalid_smtp_host")
    return host


def open_session(host: str, port: int, security: str, username: str, password: str) -> Any:
    """A logged-in SMTP session (caller quits it). Raises ``SMTPCheckError``."""
    ctx = ssl.create_default_context()
    try:
        if security == "ssl":
            conn = smtp_ssl_factory(host, port, timeout=TIMEOUT, context=ctx)
        else:
            conn = smtp_factory(host, port, timeout=TIMEOUT)
            conn.ehlo()
            if not conn.has_extn("starttls"):
                conn.quit()
                raise SMTPCheckError("tls", "That server doesn't offer an encrypted connection, so RolePilot won't "
                                     "send your password to it.")
            conn.starttls(context=ctx)
            conn.ehlo()
        try:
            conn.login(username, password)
        except smtplib.SMTPServerDisconnected as exc:
            # Gmail and Yahoo hang up at sign-in instead of replying 535 when they reject the login.
            raise SMTPCheckError("auth", "The mail server closed the connection when RolePilot signed in, so it didn't "
                                 "accept the email address or app password. Use an app password (with 2-Step "
                                 "Verification on), not your normal password.") from exc
        return conn
    except SMTPCheckError:
        raise
    except smtplib.SMTPAuthenticationError as exc:
        raise SMTPCheckError("auth", "The email address or app password was rejected. Use an app password, not "
                             "your normal password.") from exc
    except (ssl.SSLError, smtplib.SMTPNotSupportedError) as exc:
        raise SMTPCheckError("tls", "Couldn't set up an encrypted connection to that server.") from exc
    except (OSError, smtplib.SMTPException) as exc:
        raise SMTPCheckError("network", f"Couldn't connect to {host}:{port} ({type(exc).__name__}).") from exc


def check(host: str, port: int, security: str, username: str, password: str) -> None:
    conn = open_session(host, port, security, username, password)
    try:
        conn.quit()
    except (OSError, smtplib.SMTPException):
        pass
