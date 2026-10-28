"""Privacy filters (FR-011, §13.2).

Detects sensitive categories in messages. Messages containing *credentials* are always
excluded from analysis. Other categories are excluded when the user lists them in
``excluded_categories``. Included text is additionally redacted (emails, phone numbers,
card numbers…) before it is chunked, embedded, or sent to any AI provider.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.core.logging import SECRET_VALUE_PATTERNS
from app.core.text import detect_injection

CATEGORY_PATTERNS: dict[str, list[re.Pattern[str]]] = {
    "credentials": [
        *SECRET_VALUE_PATTERNS,
        re.compile(r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----"),
        re.compile(r"(?i)\bmy password is\b"),
    ],
    "contact_info": [
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
        re.compile(r"(?<!\d)(\+?\d{1,3}[\s.-]?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}(?!\d)"),
    ],
    "financial": [
        re.compile(r"\b(?:\d[ -]*?){13,19}\b"),
        re.compile(r"(?i)\b(iban|routing number|account number|bank account|sort code|bvn)\b"),
    ],
    "government_id": [
        re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
        re.compile(r"(?i)\b(passport (number|no)|national id|driver'?s licen[cs]e number|nin)\b"),
    ],
    "health": [
        re.compile(r"(?i)\b(diagnos(is|ed)|prescription|my (therapist|doctor|psychiatrist)|medication|"
                   r"depression|anxiety disorder|hiv|pregnan(t|cy))\b"),
    ],
    "relationships": [
        re.compile(r"(?i)\b(my (wife|husband|girlfriend|boyfriend|partner|ex)|divorce|breakup)\b"),
    ],
}

ALWAYS_EXCLUDED = {"credentials"}

REDACTIONS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[EMAIL]"),
    (re.compile(r"(?<!\d)(\+?\d{1,3}[\s.-]?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}(?!\d)"), "[PHONE]"),
    (re.compile(r"\b(?:\d[ -]*?){13,19}\b"), "[NUMBER]"),
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[ID]"),
    *[(p, "[SECRET]") for p in SECRET_VALUE_PATTERNS],
]


@dataclass
class FilterResult:
    include: bool
    categories: list[str] = field(default_factory=list)
    reason: str | None = None
    injection_suspected: bool = False


def classify(text: str) -> list[str]:
    found: list[str] = []
    for cat, patterns in CATEGORY_PATTERNS.items():
        if any(p.search(text) for p in patterns):
            found.append(cat)
    return found


def evaluate(text: str, excluded_categories: list[str], excluded_keywords: list[str]) -> FilterResult:
    cats = classify(text)
    injection = bool(detect_injection(text))
    blocked = [c for c in cats if c in ALWAYS_EXCLUDED or c in excluded_categories]
    if blocked:
        return FilterResult(False, cats, f"sensitive:{','.join(blocked)}", injection)
    lowered = text.lower()
    for kw in excluded_keywords:
        if kw and kw.lower() in lowered:
            return FilterResult(False, cats, "excluded_keyword", injection)
    return FilterResult(True, cats, None, injection)


def redact_for_analysis(text: str) -> str:
    for pattern, repl in REDACTIONS:
        text = pattern.sub(repl, text)
    return text
