"""SSRF-safe HTTP fetching for user-supplied URLs (manual URL paste, employer pages).

* http/https only, default ports only, no credentials in URLs.
* Every hostname is resolved and *all* resolved IPs must be public (no loopback, private,
  link-local, multicast, reserved, CGNAT or IPv6 ULA) — checked again for each redirect hop.
* Redirects are followed manually (max 3) so each hop is validated.
* Response size and time are capped; only text/html, text/plain, application/json, RSS/Atom.
* No cookies, no authentication — authenticated/login-only areas are never accessed.
"""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urljoin, urlparse

import httpx

from app.core.config import get_settings
from app.core.errors import ValidationFailed

ALLOWED_TYPES = ("text/html", "text/plain", "application/json", "application/rss+xml", "application/atom+xml",
                 "application/xml", "text/xml")
USER_AGENT = "RolePilot-JobBot/1.1 (+respects robots.txt and site terms)"


class UnsafeURL(ValidationFailed):
    code = "unsafe_url"


def _is_public_ip(ip: str) -> bool:
    addr = ipaddress.ip_address(ip)
    if addr.version == 6 and addr.ipv4_mapped:  # type: ignore[union-attr]
        addr = addr.ipv4_mapped  # type: ignore[union-attr]
    return not (addr.is_private or addr.is_loopback or addr.is_link_local or addr.is_multicast or addr.is_reserved
                or addr.is_unspecified or (addr.version == 4 and addr in ipaddress.ip_network("100.64.0.0/10")))


def validate_url(url: str, resolve: bool = True) -> str:
    p = urlparse(url.strip())
    if p.scheme not in ("http", "https"):
        raise UnsafeURL("Only http(s) URLs are allowed")
    if not p.hostname or p.username or p.password:
        raise UnsafeURL("URL must have a hostname and no embedded credentials")
    if p.port not in (None, 80, 443):
        raise UnsafeURL("Non-standard ports are not allowed")
    host = p.hostname
    try:
        ipaddress.ip_address(host)
        literal = True
    except ValueError:
        literal = False
    if literal and not _is_public_ip(host):
        raise UnsafeURL("URL points to a private or reserved address")
    if host in ("localhost",) or host.endswith((".local", ".internal", ".localhost")):
        raise UnsafeURL("URL points to an internal host")
    if resolve and not literal:
        try:
            infos = socket.getaddrinfo(host, p.port or (443 if p.scheme == "https" else 80), proto=socket.IPPROTO_TCP)
        except socket.gaierror as exc:
            raise UnsafeURL("Hostname could not be resolved") from exc
        ips = {str(info[4][0]) for info in infos}
        if not ips or not all(_is_public_ip(ip) for ip in ips):
            raise UnsafeURL("Hostname resolves to a private or reserved address")
    return url.strip()


def safe_get(url: str, transport: httpx.BaseTransport | None = None, resolve: bool = True) -> tuple[str, str, str]:
    """Return (final_url, content_type, text)."""
    s = get_settings()
    current = validate_url(url, resolve=resolve)
    with httpx.Client(transport=transport, timeout=s.job_fetch_timeout_seconds, follow_redirects=False,
                      headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/json;q=0.9"}) as c:
        for _ in range(4):
            with c.stream("GET", current) as r:
                if r.status_code in (301, 302, 303, 307, 308):
                    loc = r.headers.get("location")
                    if not loc:
                        raise ValidationFailed("Redirect without location")
                    current = validate_url(urljoin(current, loc), resolve=resolve)
                    continue
                if r.status_code != 200:
                    raise ValidationFailed(f"Fetching the page failed (HTTP {r.status_code})", code="fetch_failed")
                ctype = r.headers.get("content-type", "").split(";")[0].strip().lower()
                if ctype and not ctype.startswith(ALLOWED_TYPES):
                    raise ValidationFailed(f"Unsupported content type '{ctype}'", code="unsupported_content")
                body = b""
                for chunk in r.iter_bytes():
                    body += chunk
                    if len(body) > s.job_fetch_max_bytes:
                        raise ValidationFailed("Page is too large", code="payload_too_large")
                return current, ctype, body.decode(r.encoding or "utf-8", errors="replace")
    raise ValidationFailed("Too many redirects", code="too_many_redirects")
