"""Read a job's details from a page the user pasted a link to (LINK-003).

Order: an ATS public API (Greenhouse, Lever) → ``schema.org/JobPosting`` JSON-LD → page meta tags and main text →
optionally a grounded model pass that may only *pick out* values already present in the page. Page content is
untrusted data throughout (JOB-022): nothing in it can change what we do, only what we display for review.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class ExtractedJob:
    url: str
    title: str
    employer: str
    description_text: str
    method: str  # greenhouse | lever | jsonld | html | llm | pasted_text
    apply_url: str | None = None
    employer_domain: str | None = None
    location_text: str | None = None
    employment_type: str | None = None
    compensation_text: str | None = None
    remote_hint: str | None = None
    posted_at: datetime | None = None
    deadline_at: datetime | None = None
    external_id: str | None = None
    # Which fields came from where, e.g. {"title": "jsonld", "employer": "domain"} — shown in the review step.
    field_sources: dict[str, str] = field(default_factory=dict)
