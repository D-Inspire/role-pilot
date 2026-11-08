"""AI provider abstraction with cost tracking and budget enforcement (§7.1, §21).

Callers ask ``get_llm()`` for a provider. The default ``local`` provider returns ``None``
from ``complete`` which tells callers to use their deterministic, evidence-only template
path — so the whole product works offline and never depends on a model for policy.

Data minimisation (§13.2): callers only pass short, redacted excerpts — never whole
conversation exports — and wrap untrusted text with ``wrap_untrusted``.
"""

from __future__ import annotations

import logging
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import log_event
from app.models.system import AIUsage

logger = logging.getLogger(__name__)

# USD per 1M tokens (input, output). Estimates for budgeting only — verify against the
# provider's current pricing page before relying on them (§21).
PRICING_PER_MTOK: dict[str, tuple[float, float]] = {
    "claude-opus-5-5": (4.00, 20.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
    "gpt-4.1-mini": (0.40, 1.60),
    "gpt-4.1": (2.00, 8.00),
    "text-embedding-3-small": (0.02, 0.0),
}


@dataclass
class LLMResult:
    text: str
    model: str
    provider: str
    input_tokens: int = 0
    output_tokens: int = 0


class BudgetExceeded(Exception):
    pass


class LLMProvider(Protocol):
    name: str
    model: str

    def complete(self, system: str, user: str, *, max_tokens: int = 2000) -> LLMResult | None: ...


class LocalProvider:
    """No external calls. Signals callers to use deterministic templates."""

    name = "local"
    model = "local-template-v1"

    def complete(self, system: str, user: str, *, max_tokens: int = 2000) -> LLMResult | None:
        return None


def estimate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    in_price, out_price = PRICING_PER_MTOK.get(model, (0.0, 0.0))
    return round(input_tokens / 1e6 * in_price + output_tokens / 1e6 * out_price, 6)


def month_to_date_cost(db: Session, user_id: uuid.UUID | None) -> float:
    start = datetime.now(UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    q = select(func.coalesce(func.sum(AIUsage.estimated_cost_usd), 0.0)).where(AIUsage.created_at >= start)
    if user_id:
        q = q.where(AIUsage.user_id == user_id)
    return float(db.scalar(q) or 0.0)


def _build(name: str) -> LLMProvider | None:
    """Instantiate one provider, or ``None`` when it is local or not configured."""
    if name == "anthropic":
        from app.ai.anthropic_provider import AnthropicProvider

        return AnthropicProvider()
    from app.ai.openai_provider import OpenAIProvider, endpoint_for

    endpoint = endpoint_for(name)
    return OpenAIProvider(endpoint) if endpoint else None


def get_llm_chain() -> list[LLMProvider]:
    """The main provider followed by the configured fallbacks, deduplicated and in order.

    An empty list means templates only. Unconfigured providers (no key) are skipped.
    """
    s = get_settings()
    chain: list[LLMProvider] = []
    seen: set[str] = set()
    for name in [s.ai_provider, *s.ai_fallback_providers]:
        if name in seen or name == "local":
            continue
        seen.add(name)
        provider = _build(name)
        if provider is not None:
            chain.append(provider)
    return chain


def get_llm() -> LLMProvider:
    chain = get_llm_chain()
    return chain[0] if chain else LocalProvider()


def tracked_complete(
    db: Session,
    user_id: uuid.UUID | None,
    purpose: str,
    system: str,
    user: str,
    *,
    max_tokens: int = 2000,
    provider: LLMProvider | None = None,
    accept: Callable[[str], bool] | None = None,
) -> LLMResult | None:
    """Call the configured providers with budget checks, timing and usage recording.

    Providers are tried in chain order; an error, quota limit, truncated answer or output that ``accept``
    rejects moves on to the next one.
    Returns ``None`` when only the local provider is active, when the budget hard-stop is
    hit, or when every provider fails — callers then fall back to deterministic templates.
    """
    chain = [provider] if provider else get_llm_chain()
    chain = [p for p in chain if p.name != "local"]
    if not chain:
        return None
    s = get_settings()
    if s.ai_hard_stop_on_budget and month_to_date_cost(db, user_id) >= s.monthly_ai_budget_usd:
        log_event(logger, "ai budget exhausted; using local fallback", logging.WARNING, purpose=purpose)
        from app.notifications.service import notify

        notify(db, user_id, "cost_alert", "Monthly AI budget reached",
               "AI generation switched to the local template engine until the budget resets or is raised.",
               dedup_key=f"budget:{datetime.now(UTC):%Y-%m}:100", severity="warning")
        return None
    for llm in chain:
        started = time.monotonic()
        failed = False
        result: LLMResult | None = None
        try:
            result = llm.complete(system, user, max_tokens=max_tokens)
        except Exception as exc:  # provider errors never break the workflow
            failed = True
            response = getattr(exc, "response", None)
            log_event(logger, "ai provider call failed", logging.WARNING, provider=llm.name, purpose=purpose,
                      model=llm.model, error=type(exc).__name__,
                      http_status=getattr(response, "status_code", None))  # e.g. 404 = model retired
        if result is not None and accept is not None and not accept(result.text):
            # Unusable output (cut off, not the requested format): the next provider gets a turn.
            failed = True
            log_event(logger, "ai output rejected", logging.WARNING, provider=llm.name, purpose=purpose,
                      model=llm.model, output_tokens=result.output_tokens)
        latency = int((time.monotonic() - started) * 1000)
        db.add(AIUsage(
            user_id=user_id,
            provider=llm.name,
            model=llm.model,
            purpose=purpose,
            input_tokens=result.input_tokens if result else 0,
            output_tokens=result.output_tokens if result else 0,
            estimated_cost_usd=estimate_cost(llm.model, result.input_tokens, result.output_tokens) if result else 0.0,
            latency_ms=latency,
            success=result is not None and not failed,
        ))
        db.flush()
        if not failed:
            # A deliberate ``None`` (e.g. a refusal) means "use templates", not "try elsewhere".
            _maybe_alert_thresholds(db, user_id)
            return result
    return None


def _maybe_alert_thresholds(db: Session, user_id: uuid.UUID | None) -> None:
    s = get_settings()
    if s.monthly_ai_budget_usd <= 0:
        return
    spent = month_to_date_cost(db, user_id)
    ratio = spent / s.monthly_ai_budget_usd
    from app.notifications.service import notify

    for threshold in (50, 80, 100):
        if ratio * 100 >= threshold:
            notify(db, user_id, "cost_alert", f"AI spend reached {threshold}% of monthly budget",
                   f"Estimated month-to-date AI cost: ${spent:.2f} of ${s.monthly_ai_budget_usd:.2f}.",
                   dedup_key=f"budget:{datetime.now(UTC):%Y-%m}:{threshold}", severity="warning")
