"""Background tasks. Each task opens its own DB session and carries a correlation id."""

from __future__ import annotations

import logging
import uuid
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import session_factory
from app.core.logging import correlation_id_var, log_event, new_correlation_id
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@contextmanager
def task_session(name: str) -> Iterator[Session]:
    token = correlation_id_var.set(correlation_id_var.get() or new_correlation_id())
    db = session_factory()()
    try:
        log_event(logger, "task started", task=name)
        yield db
    finally:
        db.close()
        correlation_id_var.reset(token)


@celery_app.task(name="rolepilot.process_import")
def process_import_task(import_id: str) -> str:
    from app.ingestion.service import process_import

    with task_session("process_import") as db:
        return process_import(db, uuid.UUID(import_id)).import_status


@celery_app.task(name="rolepilot.run_publishing_job")
def run_publishing_job(job_id: str) -> str | None:
    from app.publishing.worker import execute_job

    with task_session("run_publishing_job") as db:
        job = execute_job(db, uuid.UUID(job_id))
        return job.status if job else None


@celery_app.task(name="rolepilot.dispatch_publishing")
def dispatch_publishing() -> int:
    from app.publishing.worker import due_job_ids

    with task_session("dispatch_publishing") as db:
        ids = due_job_ids(db)
    for jid in ids:
        run_publishing_job.delay(str(jid))
    return len(ids)


@celery_app.task(name="rolepilot.recover_leases")
def recover_leases() -> int:
    from app.publishing.worker import recover_stale_leases

    with task_session("recover_leases") as db:
        return recover_stale_leases(db)


@celery_app.task(name="rolepilot.reconcile_publishing_job")
def reconcile_publishing_job(job_id: str) -> dict[str, str]:
    from app.publishing.reconciliation import reconcile_job

    with task_session("reconcile_publishing_job") as db:
        return reconcile_job(db, uuid.UUID(job_id))


@celery_app.task(name="rolepilot.reconcile_all")
def reconcile_all() -> int:
    from app.models.publishing import PublishingJob
    from app.publishing.reconciliation import reconcile_job

    with task_session("reconcile_all") as db:
        ids = list(db.scalars(select(PublishingJob.id).where(PublishingJob.status == "outcome_unknown")))
        for jid in ids:
            reconcile_job(db, jid)
        return len(ids)


@celery_app.task(name="rolepilot.dispatch_job_searches")
def dispatch_job_searches() -> int:
    from app.jobs.scheduler import dispatch

    with task_session("dispatch_job_searches") as db:
        return len(dispatch(db))


@celery_app.task(name="rolepilot.execute_job_search_group")
def execute_job_search_group(user_id: str, group_id: str) -> dict[str, int]:
    from app.jobs.service import execute_run_group

    with task_session("execute_job_search_group") as db:
        return execute_run_group(db, uuid.UUID(user_id), uuid.UUID(group_id))


@celery_app.task(name="rolepilot.submit_application")
def submit_application_task(application_id: str) -> str:
    from app.applications.policy import execute_submission

    with task_session("submit_application") as db:
        return execute_submission(db, uuid.UUID(application_id)).state


@celery_app.task(name="rolepilot.send_application_email")
def send_application_email_task(application_id: str) -> str:
    """Never retried by Celery: a lost answer must go to the user, not into a second send (MAIL-011)."""
    from app.applications.email_submission import execute

    with task_session("send_application_email") as db:
        app = execute(db, uuid.UUID(application_id))
        return app.state if app else "missing"


@celery_app.task(name="rolepilot.deliver_reminders")
def deliver_reminders() -> int:
    from app.applications.policy import deliver_due_reminders

    with task_session("deliver_reminders") as db:
        return deliver_due_reminders(db)


@celery_app.task(name="rolepilot.collect_metrics")
def collect_metrics_task() -> int:
    from app.analytics.metrics import collect_metrics

    with task_session("collect_metrics") as db:
        return collect_metrics(db)


@celery_app.task(name="rolepilot.tailor_application_package")
def tailor_application_package(application_id: str, revision: int) -> int | None:
    from app.applications.policy import tailor_package

    with task_session("tailor_application_package") as db:
        return tailor_package(db, uuid.UUID(application_id), revision)
