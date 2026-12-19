"""Applicant details (JOB-025): the reusable personal and professional facts that fill application
packages, so the user never retypes them per job.

``FIELDS`` is the single source of truth for which facts exist; the web and mobile "Applicant details"
pages render from ``GET /profile/applicant``. Values the user saves are verified facts; values found in
the user's own CV are offered as suggestions and used as a fallback for contact details only.
"""

from __future__ import annotations

import re
from typing import Any

# key, label, group, multiline, hint
FIELDS: list[tuple[str, str, str, bool, str]] = [
    ("full_name", "Full name", "personal", False, "As it should appear on your CV"),
    ("email", "Email", "personal", False, ""),
    ("phone", "Phone number", "personal", False, "Include the country code, e.g. +234 …"),
    ("location", "Location", "personal", False, "City, country"),
    ("address", "Address", "personal", False, "Only if applications ask for it"),
    ("linkedin_url", "LinkedIn", "links", False, "https://linkedin.com/in/…"),
    ("github_url", "GitHub", "links", False, "https://github.com/…"),
    ("portfolio_url", "Portfolio / website", "links", False, ""),
    ("twitter_url", "X / Twitter", "links", False, ""),
    ("other_links", "Other links", "links", False, "Comma-separated, e.g. a blog or Dribbble"),
    ("current_title", "Professional title", "professional", False, "e.g. Senior Frontend Engineer"),
    ("current_company", "Current company", "professional", False, ""),
    ("years_experience", "Years of experience", "professional", False, "A number, e.g. 5"),
    ("skills", "Key skills", "professional", True, "Comma-separated, e.g. React, TypeScript, Python"),
    ("summary", "Professional summary", "professional", True, "Two or three sentences about your work"),
    ("achievements", "Key achievements", "professional", True, "One per line — only results you can stand behind"),
    ("education", "Education", "professional", True, "Degree, school, year — one per line"),
    ("certifications", "Certifications", "professional", True, "One per line"),
    ("languages", "Languages", "professional", False, "e.g. English (fluent), French (basic)"),
    ("work_authorization", "Work authorization", "application", True,
     "Where you can legally work, e.g. Nigerian citizen; can work remotely as a contractor"),
    ("sponsorship_needed", "Visa sponsorship needed?", "application", False, "e.g. No"),
    ("salary_expectation", "Salary expectation", "application", False, "e.g. USD 60,000–75,000 per year"),
    ("notice_period", "Notice period", "application", False, "e.g. 2 weeks"),
    ("availability", "Available to start", "application", False, "e.g. Immediately"),
    ("willing_to_relocate", "Willing to relocate?", "application", False, "e.g. No — remote only"),
]
FIELD_KEYS = frozenset(k for k, *_ in FIELDS)
LABELS = {k: label for k, label, *_ in FIELDS}
SENSITIVE = frozenset({"work_authorization", "sponsorship_needed", "salary_expectation", "phone", "address"})
GROUPS = [("personal", "Personal details"), ("links", "Online profiles"),
          ("professional", "Professional background"), ("application", "Common application questions")]

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_PHONE = re.compile(r"(?<![\w/])(\+?\d[\d\s().-]{7,}\d)(?![\w/])")
_LINKEDIN = re.compile(r"(?:https?://)?(?:[a-z]{2,3}\.)?linkedin\.com/in/[\w%-]+/?", re.I)
_GITHUB = re.compile(r"(?:https?://)?(?:www\.)?github\.com/[\w-]+/?(?![\w/])", re.I)
_URL = re.compile(r"(?:https?://)[\w.-]+\.[a-z]{2,}(?:/[\w./%-]*)?", re.I)


def _url(value: str) -> str:
    value = value.rstrip("/.,")
    return value if value.lower().startswith("http") else f"https://{value}"


def extract_from_cv(text: str) -> dict[str, str]:
    """Contact details found in the user's own CV. Only unambiguous patterns; never guesses."""
    out: dict[str, str] = {}
    head = text[:3000]
    if m := _EMAIL.search(head):
        out["email"] = m.group(0)
    for m in _PHONE.finditer(head):
        digits = re.sub(r"\D", "", m.group(1))
        if 9 <= len(digits) <= 15 and not re.fullmatch(r"(19|20)\d{2}\s*[-–]\s*(19|20)\d{2}", m.group(1).strip()):
            out["phone"] = m.group(1).strip()
            break
    if m := _LINKEDIN.search(text):
        out["linkedin_url"] = _url(m.group(0))
    if m := _GITHUB.search(text):
        out["github_url"] = _url(m.group(0))
    for m in _URL.finditer(head):
        u = m.group(0)
        if not re.search(r"linkedin\.com|github\.com|@", u, re.I):
            out["portfolio_url"] = _url(u)
            break
    first = next((ln.strip() for ln in text.splitlines() if ln.strip()), "")
    first = first.lstrip("# ").strip()
    if 2 <= len(first.split()) <= 4 and re.fullmatch(r"[A-Za-zÀ-ÿ'.\- ]{3,60}", first):
        out["full_name"] = first
    return out


def split_list(value: str | None) -> list[str]:
    """Comma- or newline-separated user input → clean items."""
    return [s.strip(" -•\t") for s in re.split(r"[\n,;]", value or "") if s.strip(" -•\t")]


def describe(values: dict[str, str], suggestions: dict[str, str]) -> dict[str, Any]:
    fields = [{"key": k, "label": label, "group": group, "multiline": multi, "hint": hint,
               "sensitive": k in SENSITIVE, "value": values.get(k, ""), "suggestion": suggestions.get(k)
               if k not in values else None} for k, label, group, multi, hint in FIELDS]
    filled = sum(1 for k in FIELD_KEYS if values.get(k))
    return {"groups": [{"key": k, "label": label} for k, label in GROUPS], "fields": fields,
            "completed": filled, "total": len(FIELDS)}
