"""Exact and near-duplicate detection across sources (JOB-007)."""

from __future__ import annotations

import re
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.text import jaccard
from app.jobs.normalization import FinalJob
from app.models.jobs import JobListing, JobListingSource

TITLE_SIM = 0.8
DESC_SIM = 0.8


def employer_key(name: str) -> str:
    n = re.sub(r"\(.*?\)", "", name.lower())
    n = re.sub(r"\b(inc|llc|ltd|gmbh|limited|corp|co|plc|sa|bv)\b\.?", "", n)
    return re.sub(r"[^a-z0-9]", "", n)


def find_duplicate(db: Session, fj: FinalJob, source_id: uuid.UUID | None) -> tuple[JobListing | None, str]:
    """Return (existing listing, match type) — 'external_id', 'canonical_url', 'near_duplicate' or ''."""
    if fj.raw.external_id and source_id:
        src = db.scalar(select(JobListingSource).where(JobListingSource.source_id == source_id,
                                                       JobListingSource.external_id == fj.raw.external_id))
        if src:
            return db.get(JobListing, src.job_listing_id), "external_id"
    existing = db.scalar(select(JobListing).where(JobListing.canonical_url == fj.canonical_url))
    if existing:
        return existing, "canonical_url"
    ekey = employer_key(fj.raw.employer_name)
    if fj.content_hash:
        same = db.scalar(select(JobListing).where(JobListing.content_hash == fj.content_hash))
        if same:
            return same, "near_duplicate"
    first_word = (re.findall(r"[a-z0-9]+", fj.raw.employer_name.lower()) or [""])[0]
    candidates = db.scalars(select(JobListing).where(func.lower(JobListing.employer_name).contains(first_word))
                            .limit(200)).all() if first_word else []
    for c in candidates:
        if employer_key(c.employer_name) != ekey:
            continue
        tsim = jaccard(c.title_key.split(), fj.title_key.split())
        dsim = jaccard(c.fingerprint.split(), fj.fingerprint.split())
        if (tsim >= TITLE_SIM and dsim >= 0.5) or dsim >= DESC_SIM:
            return c, "near_duplicate"
    return None, ""


def next_ref_number(db: Session) -> int:
    return int(db.scalar(select(func.max(JobListing.ref_number))) or 100) + 1
