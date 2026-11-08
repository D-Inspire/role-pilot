"""Personalised draft generation (FR-042 … FR-052).

Two paths, same guarantees:
* Deterministic template writer (default/offline). It only uses research excerpts with
  attribution and *approved* profile claims for any first-person statement.
* Optional LLM writer (OpenAI/Claude). Its output goes through exactly the same risk checks;
  it can never bypass them, and unsupported personal claims are flagged high-risk.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from app.ai.base import tracked_complete
from app.content import platform_adapters
from app.content.prompts import DRAFT_SYSTEM, DRAFT_USER, PROMPT_VERSION
from app.core.text import split_sentences, truncate, wrap_untrusted
from app.models.knowledge import ProfileClaim
from app.models.research import ResearchTopic
from app.models.user import User

ANGLE_CATEGORY = {
    "practical_implications": "explainer",
    "technical_demonstration": "tutorial",
    "comparison_of_approaches": "analysis",
    "analysis_of_real_problem": "analysis",
    "reasoned_question": "discussion",
    "documented_personal_lesson": "personal_lesson",
}

HOOKS: dict[str, list[str]] = {
    "practical_implications": [
        "{subject} folks: this one matters more than the headline suggests.",
        "The interesting part of this {subject} update isn't the announcement — it's what it changes in practice.",
        "If you work with {subject}, here's how I'd think about this.",
    ],
    "technical_demonstration": [
        "A small {subject} pattern worth trying this week.",
        "Here's a concrete way to apply this in a {subject} codebase.",
        "Less theory, more code: a practical {subject} walkthrough.",
    ],
    "comparison_of_approaches": [
        "Two ways to approach {subject} — and the choice is less obvious than it looks.",
        "Choosing between {subject} approaches? The trade-off people underestimate is the interesting part.",
        "There's no universal winner here, but there is a useful way to decide.",
    ],
    "analysis_of_real_problem": [
        "Most {subject} problems like this don't start where you'd expect.",
        "This is a real {subject} problem worth understanding before it reaches production.",
        "The warning signs here are easy to miss.",
    ],
    "reasoned_question": [
        "An honest question for people working with {subject}:",
        "Does this change how we should approach {subject}? I'm genuinely unsure.",
        "I'd like to hear informed counterpoints on this one.",
    ],
    # Personal hooks only claim what an approved claim supports: that the user works with the subject.
    "documented_personal_lesson": [
        "Notes from my hands-on {subject} work.",
        "I work with {subject} day to day — here's what stands out to me.",
        "From my own {subject} work: what I'd pay attention to here.",
    ],
}

ANALYSIS: dict[str, list[str]] = {
    "practical_implications": [
        "Revisit where your current {subject} setup makes assumptions this could change.",
        "Measure before and after — a quick benchmark beats a long debate.",
        "Write down the decision and the reason, so the next person doesn't have to rediscover it.",
    ],
    "technical_demonstration": [
        "Start with the smallest version you can test in isolation.",
        "Add a test that fails without the change, so you know it's doing something.",
        "Roll it out behind a flag before making it the default.",
    ],
    "comparison_of_approaches": [
        "Pick based on your constraints (team skills, scale, operational cost), not popularity.",
        "Prototype both against one realistic workload before committing.",
        "Keep an exit path: isolate the choice behind a small interface.",
    ],
    "analysis_of_real_problem": [
        "Look for the root cause in configuration and defaults, not just code.",
        "Add monitoring for the early warning signs so you catch it before users do.",
        "Document the mitigation and share it with the team.",
    ],
    "reasoned_question": [
        "Arguments for: it addresses a real pain point for many teams.",
        "Arguments against: the cost of change may outweigh the benefit for smaller projects.",
        "My current view: worth evaluating, but measure it in your own context first.",
    ],
    # No invented anecdotes here (FR-047): the only first-person line is the evidence-backed
    # sentence added in template_draft; these are general recommendations.
    "documented_personal_lesson": [
        "If you try this, start with one small, isolated change you can measure.",
        "Check the defaults and configuration first — that's where surprises usually hide.",
        "Write the decision down so the next iteration starts from evidence, not memory.",
    ],
}

QUESTIONS = [
    "How are you handling this in your {subject} work?",
    "What trade-offs have you seen with this?",
    "Would this change your approach? Why or why not?",
]

TONE_PREFIX = {
    "thoughtful": "",
    "practical": "Practically speaking: ",
    "conversational": "Quick thought: ",
    "authoritative": "",
}


@dataclass
class GeneratedDraft:
    platform: str
    category: str
    hook: str
    content: str
    thread_parts: list[str] = field(default_factory=list)
    hashtags: list[str] = field(default_factory=list)
    personal_references: list[dict[str, Any]] = field(default_factory=list)
    model: str = "local-template-v1"
    prompt_version: str = PROMPT_VERSION


def _subject(topic: ResearchTopic, claims: list[ProfileClaim]) -> str:
    from app.core.taxonomy import find_skills

    found = list(find_skills(topic.title + " " + topic.angle).keys())
    claimed = {c.subject for c in claims}
    for s in found:
        if s in claimed:
            return s
    return found[0] if found else topic.content_pillar


def _hashtags(subject: str, pillar: str, n: int) -> list[str]:
    tags = []
    for t in (subject, pillar.split("&")[0]):
        tag = "#" + re.sub(r"[^A-Za-z0-9]", "", t.title().replace(" ", ""))
        if len(tag) > 2 and tag not in tags:
            tags.append(tag)
    return tags[:n]


def _key_point(topic: ResearchTopic, reading_level: str) -> str:
    refs = topic.source_references or []
    if not refs:
        return ""
    lead = refs[0]
    sentences = split_sentences(lead.get("excerpt", ""))
    point = truncate(sentences[0] if sentences else lead.get("title", ""), 220)
    publisher = lead.get("publisher") or lead.get("domain") or "the source"
    if reading_level == "general":
        return f'In plain terms, {publisher} [1] describes it like this: "{point}"'
    return f'The core point from {publisher} [1]: "{point}"'


def template_draft(topic: ResearchTopic, platform: str, claims: list[ProfileClaim], *, tone: str, length: str,
                   reading_level: str, audience: str, hook_variant: int = 0, feedback: str | None = None
                   ) -> GeneratedDraft:
    rules = platform_adapters.RULES[platform]
    subject = _subject(topic, claims)
    personal_ok = topic.angle_type == "documented_personal_lesson" and any(
        c.subject == subject and c.claim_type in ("demonstrated_skill", "stated_experience") for c in claims)
    angle_type = topic.angle_type if (topic.angle_type != "documented_personal_lesson" or personal_ok) \
        else "practical_implications"
    hooks = HOOKS[angle_type]
    hook = hooks[hook_variant % len(hooks)].format(subject=subject)
    concise = bool(feedback and re.search(r"\b(shorter|concise|brief|tighter)\b", feedback, re.IGNORECASE))
    if concise:
        length = {"long": "medium", "medium": "short"}.get(length, "short")
    points = ANALYSIS[angle_type]
    n_points = {"short": 1, "medium": 3, "long": 3}[length]
    key = _key_point(topic, reading_level)
    lines: list[str] = []
    if length != "short" or platform != "x":
        lines.append(f"{TONE_PREFIX.get(tone, '')}{topic.title} [1].")
    if key:
        lines.append(key)
    if personal_ok:
        # Backed by an approved demonstrated/stated claim for this subject — nothing more specific is asserted.
        lines.append(f"I work hands-on with {subject}, so this one is close to my day-to-day.")
    if platform == "linkedin" and n_points > 1:
        lines.append("What I'd take from it:")
        lines.extend(f"→ {p.format(subject=subject)}" for p in points[:n_points])
    elif platform == "facebook" and n_points > 1:
        lines.append("A few practical takeaways:")
        lines.extend(f"• {p.format(subject=subject)}" for p in points[:n_points])
    else:
        lines.extend(p.format(subject=subject) for p in points[:n_points])
    if length == "long":
        lines.append(f"For {audience or 'teams'}, the useful move is to treat this as an experiment rather than a "
                     f"mandate: try it, measure it, and keep what works.")
    lines.append(QUESTIONS[hook_variant % len(QUESTIONS)].format(subject=subject))
    refs = topic.source_references or []
    if refs:
        lines.append(f"[1] {refs[0]['url']}")
    hashtags = _hashtags(subject, topic.content_pillar, rules.max_hashtags)
    sep = "\n\n" if platform != "x" else "\n"
    body = sep.join(lines)
    if hashtags and platform != "x":
        body += "\n\n" + " ".join(hashtags)
    thread: list[str] = []
    if platform == "x":
        full = f"{hook}\n{body}"
        thread = platform_adapters.split_thread(full) if platform_adapters.x_weighted_length(full) > 280 else []
    return GeneratedDraft(platform=platform, category=ANGLE_CATEGORY.get(angle_type, "analysis"), hook=hook,
                          content=body, thread_parts=thread, hashtags=hashtags,
                          personal_references=(topic.personal_references or []) if personal_ok else [])


def _parse_draft_json(text: str) -> dict[str, Any] | None:
    """The model's {"hook", "body", "hashtags"} object, tolerating code fences and surrounding prose."""
    raw = text.strip()
    raw = raw[raw.find("{"): raw.rfind("}") + 1]
    try:
        data = json.loads(raw)
    except ValueError:
        return None
    if not isinstance(data, dict) or not str(data.get("hook", "")).strip() or not str(data.get("body", "")).strip():
        return None
    return data


def llm_draft(db: Session, user: User, topic: ResearchTopic, platform: str, claims: list[ProfileClaim], *,
              tone: str, length: str, reading_level: str, audience: str, feedback: str | None
              ) -> GeneratedDraft | None:
    rules = platform_adapters.RULES[platform]
    facts = "\n".join(f"- {c.claim_type}: {c.subject}" for c in claims
                      if c.claim_type in ("demonstrated_skill", "stated_experience")) or "- (none)"
    sources = "\n".join(
        f"[{i + 1}] {r.get('title', '')} — {r.get('publisher') or r.get('domain')} "
        f"(published {r.get('published_at') or 'unknown'})\n" + wrap_untrusted(r.get("domain", "web"),
                                                                                  r.get("excerpt", "")[:600])
        for i, r in enumerate((topic.source_references or [])[:4]))
    user_prompt = DRAFT_USER.format(
        platform=platform, platform_rules=rules.style, tone=tone, length=length, reading_level=reading_level,
        audience=audience or "technology professionals", title=topic.title, angle_type=topic.angle_type,
        angle=topic.angle, breaking=str(topic.is_breaking).lower(), personal_facts=facts,
        feedback=wrap_untrusted("user_feedback", feedback or "none"), sources=sources)
    # 4000 leaves room for reasoning models' hidden thinking; output that isn't the requested JSON moves on
    # to the next provider instead of silently dropping to the template.
    result = tracked_complete(db, user.id, "draft_generation", DRAFT_SYSTEM, user_prompt, max_tokens=4000,
                              accept=lambda text: _parse_draft_json(text) is not None)
    if result is None:
        return None
    data = _parse_draft_json(result.text)
    if data is None:
        return None
    try:
        hook, body = str(data["hook"])[:500], str(data["body"])[:rules.max_chars]
        hashtags = [str(h) for h in data.get("hashtags", [])][: rules.max_hashtags]
    except (ValueError, KeyError, TypeError):
        return None
    refs = topic.source_references or []
    if refs and refs[0]["url"] not in body:
        body += f"\n\n[1] {refs[0]['url']}"
    thread: list[str] = []
    if platform == "x" and platform_adapters.x_weighted_length(f"{hook}\n{body}") > 280:
        thread = platform_adapters.split_thread(f"{hook}\n{body}")
    return GeneratedDraft(platform=platform, category=ANGLE_CATEGORY.get(topic.angle_type, "analysis"), hook=hook,
                          content=body, thread_parts=thread, hashtags=hashtags, model=result.model)


def hook_variants(topic: ResearchTopic, claims: list[ProfileClaim], n: int = 3) -> list[str]:
    subject = _subject(topic, claims)
    personal_ok = any(c.subject == subject and c.claim_type in ("demonstrated_skill", "stated_experience")
                      for c in claims)
    types = [topic.angle_type] if (topic.angle_type != "documented_personal_lesson" or personal_ok) \
        else ["practical_implications"]
    types += [t for t in ("reasoned_question", "comparison_of_approaches") if t not in types]
    out: list[str] = []
    for t in types:
        for h in HOOKS[t]:
            out.append(h.format(subject=subject))
    return out[:n]
