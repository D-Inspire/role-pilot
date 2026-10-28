"""Twice-daily discovery schedule in the user's timezone (JOB-005, §B.4).

* Run times (default 08:00 and 18:00) are interpreted in the user's IANA timezone and persisted
  as UTC. DST: a non-existent local time (spring-forward gap) runs at the shifted wall time; an
  ambiguous time (fall-back) runs once, at its first occurrence (``fold=0``).
* Idempotent: each run is keyed by ``slot_key`` and protected by a unique constraint, so a
  dispatcher firing repeatedly — or several workers — can never run a slot twice.
* Missed-run recovery: if the worker was down, only the most recent missed slot (within the
  last 12 hours) is run once; older missed slots are skipped rather than replayed.
"""

from __future__ import annotations

import random
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.jobs import JobSearchPreferences, JobSearchRun
from app.models.user import User

RECOVERY_WINDOW = timedelta(hours=12)


def slot_times(run_times: list[str], tz: str, day: date) -> list[tuple[str, datetime]]:
    zone = ZoneInfo(tz or "UTC")
    out = []
    for rt in run_times:
        hh, mm = (int(x) for x in rt.split(":"))
        local = datetime.combine(day, time(hh, mm), tzinfo=zone)  # fold=0
        utc = local.astimezone(UTC)
        key = f"sched:{day.isoformat()}T{rt}@{tz}"
        out.append((key, utc))
    return out


def latest_due_slot(prefs: JobSearchPreferences, now: datetime) -> tuple[str, datetime] | None:
    zone = ZoneInfo(prefs.timezone or "UTC")
    today = now.astimezone(zone).date()
    candidates: list[tuple[str, datetime]] = []
    for day in (today - timedelta(days=1), today):
        candidates += slot_times(prefs.run_times or ["08:00", "18:00"], prefs.timezone, day)
    due = [(k, t) for k, t in candidates if t <= now and now - t <= RECOVERY_WINDOW]
    return max(due, key=lambda x: x[1]) if due else None


def dispatch(db: Session, now: datetime | None = None, enqueue: bool = True) -> list[dict[str, Any]]:
    """Called by Celery beat every few minutes."""
    from app.jobs.service import create_run_group

    now = now or datetime.now(UTC)
    started: list[dict[str, Any]] = []
    for prefs in db.scalars(select(JobSearchPreferences).where(JobSearchPreferences.schedule_enabled.is_(True),
                                                               JobSearchPreferences.discovery_paused.is_(False))).all():
        slot = latest_due_slot(prefs, now)
        if slot is None:
            continue
        key, _ = slot
        if db.scalar(select(JobSearchRun.id).where(JobSearchRun.user_id == prefs.user_id,
                                                   JobSearchRun.slot_key == key)) is not None:
            continue
        user = db.get(User, prefs.user_id)
        if user is None or not user.is_active:
            continue
        group, runs = create_run_group(db, user, "scheduled", key)
        if not runs:
            continue
        started.append({"user_id": str(user.id), "slot": key, "group": str(group), "sources": len(runs)})
        if enqueue:
            from app.workers.tasks import execute_job_search_group

            jitter = random.randint(0, max(0, get_settings().job_scheduler_jitter_seconds))
            execute_job_search_group.apply_async(args=[str(user.id), str(group)], countdown=jitter)
    return started


def next_runs(prefs: JobSearchPreferences, now: datetime | None = None, n: int = 2) -> list[str]:
    now = now or datetime.now(UTC)
    zone = ZoneInfo(prefs.timezone or "UTC")
    today = now.astimezone(zone).date()
    upcoming: list[datetime] = []
    for d in range(0, 3):
        upcoming += [t for _, t in slot_times(prefs.run_times or ["08:00", "18:00"], prefs.timezone,
                                              today + timedelta(days=d)) if t > now]
    return [t.isoformat() for t in sorted(upcoming)[:n]]
