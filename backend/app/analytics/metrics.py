"""Metrics collection (FR-075) and performance analysis relative to the user's own history
(FR-076 … FR-081, §2.2). Language deliberately says "associated with", never "caused"."""

from __future__ import annotations

import statistics
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai.base import month_to_date_cost
from app.core.config import get_settings
from app.integrations.base import PublishError
from app.integrations.registry import adapter_for_account, load_token
from app.models.content import Approval, Draft
from app.models.publishing import ConnectedAccount, PostMetric, PublishingJob
from app.models.research import ResearchTopic
from app.models.system import AIUsage, FeedbackEvent
from app.models.user import User

ENGAGEMENT_KEYS = {"reactions", "comments", "shares", "like_count", "reply_count", "retweet_count", "quote_count"}
MIN_SAMPLE = 5
CAUSATION_NOTE = ("Engagement differences show association, not causation — timing, audience and platform "
                  "algorithms also play a role. Small samples are unreliable.")


def collect_metrics(db: Session, now: datetime | None = None) -> int:
    now = now or datetime.now(UTC)
    jobs = db.scalars(select(PublishingJob).where(PublishingJob.status == "published",
                                                  PublishingJob.published_at >= now - timedelta(days=30),
                                                  PublishingJob.connected_account_id.is_not(None))).all()
    stored = 0
    for job in jobs:
        acct = db.get(ConnectedAccount, job.connected_account_id)
        if acct is None or acct.authorization_status != "connected" or not job.external_post_id:
            continue
        adapter = adapter_for_account(db, acct)
        if not adapter.capabilities.metrics:
            continue  # only collect what the authorized API supports
        try:
            metrics = adapter.fetch_available_metrics(load_token(db, acct.token_reference).access_token,
                                                      job.external_post_id)
        except PublishError:
            continue
        for k, v in metrics.items():
            db.add(PostMetric(publishing_job_id=job.id, metric_type=k, metric_value=v, source_platform=job.platform,
                              captured_at=now))
            stored += 1
    db.commit()
    return stored


def _latest_metrics(db: Session, job_ids: list[Any]) -> dict[Any, dict[str, float]]:
    out: dict[Any, dict[str, float]] = defaultdict(dict)
    if not job_ids:
        return out
    rows = db.scalars(select(PostMetric).where(PostMetric.publishing_job_id.in_(job_ids))
                      .order_by(PostMetric.captured_at)).all()
    for m in rows:
        out[m.publishing_job_id][m.metric_type] = m.metric_value  # last capture wins
    return out


def overview(db: Session, user: User) -> dict[str, Any]:
    drafts = db.scalars(select(Draft).where(Draft.user_id == user.id)).all()
    status_counts = Counter(d.status for d in drafts)
    approvals = db.scalars(select(Approval).join(Draft, Draft.id == Approval.draft_id)
                           .where(Draft.user_id == user.id)).all()
    decisions = Counter(a.decision for a in approvals)
    edited = sum(1 for d in drafts if d.revision_number > 1)
    jobs = db.scalars(select(PublishingJob).where(PublishingJob.user_id == user.id)).all()
    job_status = Counter(j.status for j in jobs)
    published = [j for j in jobs if j.status == "published"]
    metrics = _latest_metrics(db, [j.id for j in published])
    draft_by_id = {d.id: d for d in drafts}
    topics = {t.id: t for t in db.scalars(select(ResearchTopic).where(ResearchTopic.user_id == user.id)).all()}

    def engagement(job: PublishingJob) -> float | None:
        m = metrics.get(job.id)
        if not m:
            return None
        return sum(v for k, v in m.items() if k in ENGAGEMENT_KEYS)

    scored = [(j, e) for j in published if (e := engagement(j)) is not None]
    baseline = statistics.median([e for _, e in scored]) if scored else None
    groups: dict[str, dict[str, list[float]]] = {"pillar": defaultdict(list), "platform": defaultdict(list),
                                                 "category": defaultdict(list)}
    for j, e in scored:
        d = draft_by_id.get(j.draft_id)
        if d is None:
            continue
        t = topics.get(d.topic_id) if d.topic_id else None
        groups["platform"][d.platform].append(e)
        groups["category"][d.category].append(e)
        if t:
            groups["pillar"][t.content_pillar].append(e)
    comparisons: dict[str, list[dict[str, Any]]] = {}
    for gname, g in groups.items():
        comparisons[gname] = [
            {"key": k, "n": len(v), "median_engagement": statistics.median(v),
             "relative_to_baseline": round(statistics.median(v) / baseline, 2) if baseline else None,
             "reliable": len(v) >= MIN_SAMPLE}
            for k, v in sorted(g.items())]
    weekly: dict[str, dict[str, float]] = defaultdict(lambda: {"published": 0, "engagement": 0.0})
    for j in published:
        if j.published_at:
            wk = (j.published_at - timedelta(days=j.published_at.weekday())).strftime("%Y-%m-%d")
            weekly[wk]["published"] += 1
            weekly[wk]["engagement"] += engagement(j) or 0.0
    feedback = db.scalars(select(FeedbackEvent).where(FeedbackEvent.user_id == user.id,
                                                      FeedbackEvent.resource_type == "draft")).all()
    ratings = [f.rating for f in feedback if f.rating]
    return {
        "drafts": {"total": len(drafts), "by_status": dict(status_counts), "edited": edited,
                   "edit_rate": round(edited / len(drafts), 2) if drafts else 0.0},
        "approvals": {"approved": decisions.get("approved", 0), "auto_approved": decisions.get("auto_approved", 0),
                      "rejected": decisions.get("rejected", 0),
                      "acceptance_rate": round(decisions.get("approved", 0) /
                                               max(1, decisions.get("approved", 0) + decisions.get("rejected", 0)), 2)},
        "publishing": {"by_status": dict(job_status), "published": len(published)},
        "performance": {"baseline_median_engagement": baseline, "posts_with_metrics": len(scored),
                        "comparisons": comparisons, "note": CAUSATION_NOTE},
        "over_time": [{"week": k, **v} for k, v in sorted(weekly.items())],
        "feedback": {"count": len(feedback), "average_rating": round(statistics.mean(ratings), 2) if ratings else None,
                     "labels": dict(Counter(f.label for f in feedback if f.label))},
        "recommendations": recommendations(user, comparisons, published),
        "costs": cost_summary(db, user),
    }


def recommendations(user: User, comparisons: dict[str, list[dict[str, Any]]],
                    published: list[PublishingJob]) -> list[dict[str, str]]:
    recs: list[dict[str, str]] = []
    for gname in ("pillar", "category", "platform"):
        for row in comparisons.get(gname, []):
            if not row["reliable"] or row["relative_to_baseline"] is None:
                continue
            if row["relative_to_baseline"] >= 1.3:
                recs.append({"type": f"{gname}_mix", "message":
                             f"Posts in {gname} '{row['key']}' have been associated with {row['relative_to_baseline']}× "
                             f"your median engagement (n={row['n']}). Consider a little more of it.",
                             "confidence": "moderate"})
            elif row["relative_to_baseline"] <= 0.7:
                recs.append({"type": f"{gname}_mix", "message":
                             f"{gname.title()} '{row['key']}' has been associated with lower engagement "
                             f"({row['relative_to_baseline']}× median, n={row['n']}). Try a different angle before "
                             "dropping it.", "confidence": "moderate"})
    recent = [j for j in published if j.published_at and j.published_at >= datetime.now(UTC) - timedelta(days=28)]
    per_week = len(recent) / 4
    if user.posting_frequency_per_week and per_week < user.posting_frequency_per_week * 0.5:
        recs.append({"type": "cadence", "message": f"You've published ~{per_week:.1f} posts/week vs a target of "
                                                   f"{user.posting_frequency_per_week}. Scheduling a few approved "
                                                   "drafts ahead may help.", "confidence": "high"})
    if not recs:
        recs.append({"type": "info", "message": f"Not enough published posts with metrics yet (need ≥{MIN_SAMPLE} "
                                                "per group) for reliable recommendations.", "confidence": "n/a"})
    return recs


def cost_summary(db: Session, user: User) -> dict[str, Any]:
    s = get_settings()
    spent = month_to_date_cost(db, user.id)
    start = datetime.now(UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    rows = db.execute(select(AIUsage.purpose, func.count(), func.sum(AIUsage.input_tokens),
                             func.sum(AIUsage.output_tokens), func.sum(AIUsage.estimated_cost_usd))
                      .where(AIUsage.user_id == user.id, AIUsage.created_at >= start)
                      .group_by(AIUsage.purpose)).all()
    return {"month_to_date_usd": round(spent, 4), "monthly_budget_usd": s.monthly_ai_budget_usd,
            "budget_used_pct": round(100 * spent / s.monthly_ai_budget_usd, 1) if s.monthly_ai_budget_usd else None,
            "hard_stop_enabled": s.ai_hard_stop_on_budget, "provider": s.ai_provider,
            "by_purpose": [{"purpose": p, "calls": c, "input_tokens": int(i or 0), "output_tokens": int(o or 0),
                            "cost_usd": round(float(cost or 0), 4)} for p, c, i, o, cost in rows],
            "note": "Estimates based on configured per-token prices; verify against provider invoices."}
