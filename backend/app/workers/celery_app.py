"""Celery application (durable Redis-backed queue) and beat schedule."""

from __future__ import annotations

from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery("rolepilot", broker=settings.redis_url, backend=settings.redis_url,
                    include=["app.workers.tasks"])
celery_app.conf.update(
    task_always_eager=settings.celery_task_always_eager,
    task_eager_propagates=True,
    task_acks_late=True,  # a task is re-delivered if the worker dies mid-run (jobs are idempotent)
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_serializer="json",
    accept_content=["json"],
    result_expires=3600,
    timezone="UTC",
    beat_schedule={
        "dispatch-due-publishing-jobs": {"task": "rolepilot.dispatch_publishing", "schedule": 60.0},
        "recover-stale-publishing-leases": {"task": "rolepilot.recover_leases", "schedule": 300.0},
        "reconcile-uncertain-publications": {"task": "rolepilot.reconcile_all", "schedule": 600.0},
        "dispatch-job-searches": {"task": "rolepilot.dispatch_job_searches", "schedule": 300.0},
        "deliver-reminders": {"task": "rolepilot.deliver_reminders", "schedule": 900.0},
        "collect-post-metrics": {"task": "rolepilot.collect_metrics", "schedule": 6 * 3600.0},
    },
)
