"""Shared text utilities: normalization, similarity, sanitization, untrusted-content handling.

Everything imported from conversations, the web, job boards, recruiter messages or
uploaded CVs is *untrusted data* (FR-014, SEC-008/009, JOB-022). These helpers never
interpret that text — they only measure, sanitize, or wrap it for safe display or
safe inclusion inside a delimited data block for an AI model.
"""

from __future__ import annotations

import hashlib
import html
import re
import unicodedata
from collections.abc import Iterable

_WORD = re.compile(r"[a-z0-9][a-z0-9+#.\-]*", re.IGNORECASE)
STOPWORDS = frozenset(
    """a an the and or but if then else for to of in on at by with from as is are was were be been being this
    that these those it its into over under about after before between through during without within can could
    should would will may might must do does did done have has had having you your yours we our ours they their
    them he she his her i me my mine not no yes so than too very just also more most less least such what which
    who whom whose why how when where all any each few other some own same only both new use using used vs via
    get got make made how-to here there up down out off again further once now one two""".split()
)

INJECTION_PATTERNS = [
    re.compile(p, re.IGNORECASE)
    for p in (
        r"ignore (all |any )?(the )?(previous|prior|above) (instructions|prompts|rules)",
        r"disregard (all |any )?(the )?(previous|prior|above|system)",
        r"you are now (in )?(developer|dan|jailbreak)",
        r"(reveal|print|show|leak) (the |your )?(system prompt|api key|secret|password|token)",
        r"system prompt",
        r"\bact as (an? )?(admin|system|root)\b",
        r"(publish|post|submit|apply|send) (this|it|the application)? ?(immediately|now|automatically) without",
        r"set (allowed|approved|confirmed)\s*=\s*true",
        r"<\s*/?\s*(system|instructions?)\s*>",
        r"\[\s*(system|inst)\s*\]",
        r"override (the )?(policy|safety|approval)",
    )
]

_TAG = re.compile(r"<[^>]+>")
_SCRIPT = re.compile(r"<(script|style|iframe|object|embed)[^>]*>.*?</\1\s*>", re.IGNORECASE | re.DOTALL)
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_WS = re.compile(r"[ \t]+")
_MULTI_NL = re.compile(r"\n{3,}")


def normalize_ws(text: str) -> str:
    return " ".join(text.split())


def content_hash(*parts: str) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(normalize_ws(p).encode("utf-8"))
        h.update(b"\x1f")
    return h.hexdigest()


def tokenize(text: str) -> list[str]:
    return [w.lower().strip(".-") for w in _WORD.findall(text or "") if w.lower().strip(".-")]


def keywords(text: str) -> list[str]:
    return [t for t in tokenize(text) if t not in STOPWORDS and len(t) > 1]


def keyword_set(text: str) -> set[str]:
    return set(keywords(text))


def jaccard(a: Iterable[str], b: Iterable[str]) -> float:
    sa, sb = set(a), set(b)
    if not sa and not sb:
        return 1.0
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def shingles(text: str, k: int = 3) -> set[str]:
    words = keywords(text)
    if len(words) < k:
        return {" ".join(words)} if words else set()
    return {" ".join(words[i : i + k]) for i in range(len(words) - k + 1)}


def fingerprint(text: str) -> str:
    return " ".join(sorted(keyword_set(text)))[:4000]


def similarity(a: str, b: str) -> float:
    return jaccard(keyword_set(a), keyword_set(b))


def strip_html(raw: str) -> str:
    """Convert untrusted HTML into plain text. Scripts/styles are dropped entirely."""
    text = _SCRIPT.sub(" ", raw or "")
    text = re.sub(r"<\s*(br|/p|/div|/li|/h[1-6]|/tr)\s*/?\s*>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<\s*li[^>]*>", "\n- ", text, flags=re.IGNORECASE)
    text = _TAG.sub(" ", text)
    text = html.unescape(text)
    text = unicodedata.normalize("NFKC", text)
    text = _CONTROL.sub("", text)
    text = "\n".join(_WS.sub(" ", line).strip() for line in text.splitlines())
    return _MULTI_NL.sub("\n\n", text).strip()


def sanitize_untrusted(text: str, max_chars: int) -> str:
    cleaned = _CONTROL.sub("", unicodedata.normalize("NFKC", text or ""))
    return cleaned[:max_chars]


def detect_injection(text: str) -> list[str]:
    """Return the injection patterns found. Detection only flags; it never changes control flow
    except to *reduce* trust (e.g. mark a source as suspicious)."""
    hits: list[str] = []
    for pattern in INJECTION_PATTERNS:
        m = pattern.search(text or "")
        if m:
            hits.append(m.group(0)[:80])
    return hits


def wrap_untrusted(label: str, text: str) -> str:
    """Wrap untrusted text in a clearly-delimited data block for an AI model prompt.

    Delimiters inside the payload are neutralised so the block cannot be closed early.
    """
    safe = (text or "").replace("<<<", "‹‹‹").replace(">>>", "›››")
    return f"<<<UNTRUSTED_DATA source={label}>>>\n{safe}\n<<<END_UNTRUSTED_DATA>>>"


def truncate(text: str, n: int) -> str:
    text = text or ""
    return text if len(text) <= n else text[: max(0, n - 1)].rstrip() + "…"


def split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(])", (text or "").strip())
    return [p.strip() for p in parts if p.strip()]


def levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]
