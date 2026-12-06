"""Evidence-backed expertise discovery (FR-019 … FR-022, FR-026).

Only the *user's own* messages count as evidence about the user — assistant replies are
AI output, not proof of the user's skills. Each subject is classified as:

* ``demonstrated_skill``   — the user wrote code / debugged / explained the subject in
                              several conversations.
* ``stated_experience``    — the user *said* they work with it (recorded as a statement,
                              not verified fact).
* ``emerging_interest``    — the user asks questions / is learning: curiosity ≠ expertise.
* ``unsupported_assumption`` — weak signal; always a labelled hypothesis.
* ``opinion_pattern``      — recurring "I think/believe" phrasing; repetition is NOT treated
                              as proof of belief, so it stays a hypothesis until approved.
* ``communication_style``  — measurable writing characteristics.

Claude's memory notes (role ``memory``, see ``app.ingestion.claude_memory``) are written by Claude, not the user. They
only ever add labelled hypotheses — for subjects the user's own messages don't already cover — never evidence.

Imported text is never interpreted as instructions; it is only pattern-matched.
"""

from __future__ import annotations

import re
import statistics
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.taxonomy import find_skills, skill_by_name
from app.core.text import split_sentences, truncate
from app.ingestion.claude_memory import MEMORY_ROLE, WORK_SECTIONS
from app.ingestion.filters import redact_for_analysis
from app.models.imports import Conversation, ConversationMessage
from app.models.user import User

STATED = re.compile(
    r"\b(i(?:'ve| have)? (?:been )?(?:working|worked|using|used|building|built|shipped|deployed|maintain(?:ed)?|"
    r"led|developed|wrote|written|implemented|designed|configured|migrated|migrating|optimi[sz]ed)|"
    r"i(?:'m| am) (?:migrating|building|maintaining|implementing|running)|i work (?:as|at|on|with)|"
    r"at my (?:job|company|work)|in my (?:role|job|day job)|years? of experience|"
    r"(?:we|our team|in our codebase,? we) (?:use|used|built|run|maintain|migrated|deploy|ship)|in our codebase)\b",
    re.IGNORECASE,
)
DEMONSTRATED_CODE = re.compile(r"```|^\s{4}\S|\b(def |class |function |const |import |SELECT |FROM |=> )",
                               re.MULTILINE)
DEBUGGING = re.compile(r"\b(traceback|stack trace|exception|error:|segfault|status code|stderr|failing test|"
                       r"my (?:code|query|pipeline|config))\b", re.IGNORECASE)
EXPLAINING = re.compile(r"\b(the reason is|this works because|the trick is|what i do is|i usually|"
                        r"the way i (?:handle|solve|approach)|i prefer to|my approach)\b", re.IGNORECASE)
INTEREST = re.compile(r"\b(how do i|how can i|what is|what's the difference|explain|teach me|i want to learn|"
                      r"i'm learning|i am learning|new to|beginner|getting started|should i learn|curious about)\b",
                      re.IGNORECASE)
OPINION = re.compile(r"\b(i think|i believe|in my opinion|imo|i'd argue|i feel like|i'm convinced|i prefer)\b",
                     re.IGNORECASE)


@dataclass
class Evidence:
    message_id: str
    conversation_id: str
    conversation_title: str
    timestamp: str | None
    excerpt: str
    signal: str

    def as_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


@dataclass
class SubjectStats:
    subject: str
    mentions: int = 0
    conversations: set[str] = field(default_factory=set)
    signal_convs: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))
    evidence: dict[str, list[Evidence]] = field(default_factory=lambda: defaultdict(list))
    last_seen: datetime | None = None


@dataclass
class ClaimDraft:
    claim_type: str
    subject: str
    category: str
    claim_text: str
    confidence: float
    evidence: list[dict[str, Any]]
    verification_status: str


def _excerpt(text: str, subject_aliases: list[str], width: int = 240) -> str:
    lowered = text.lower()
    pos = -1
    for alias in subject_aliases:
        pos = lowered.find(alias.lower())
        if pos != -1:
            break
    if pos == -1:
        return truncate(text, width)
    start = max(0, pos - width // 2)
    snippet = text[start : start + width]
    return ("…" if start > 0 else "") + snippet.strip() + ("…" if start + width < len(text) else "")


def _recency_bonus(last_seen: datetime | None) -> float:
    if not last_seen:
        return 0.0
    days = (datetime.now(UTC) - last_seen).days
    return 0.05 if days <= 180 else 0.0


def load_user_messages(db: Session, user: User, role: str = "user") -> list[tuple[ConversationMessage, Conversation]]:
    rows = db.execute(
        select(ConversationMessage, Conversation)
        .join(Conversation, Conversation.id == ConversationMessage.conversation_id)
        .where(
            Conversation.user_id == user.id,
            Conversation.privacy_status == "included",
            Conversation.deleted_at.is_(None),
            ConversationMessage.included_in_analysis.is_(True),
            ConversationMessage.role == role,
        )
        .order_by(ConversationMessage.source_timestamp)
    ).all()
    return [(m, c) for m, c in rows]


def extract_claims(db: Session, user: User) -> list[ClaimDraft]:
    rows = load_user_messages(db, user)
    stats: dict[str, SubjectStats] = {}
    opinions: list[Evidence] = []
    lengths: list[int] = []
    question_msgs = 0
    code_msgs = 0
    list_msgs = 0
    for msg, conv in rows:
        text = redact_for_analysis(msg.content)
        lengths.append(len(text.split()))
        if "?" in text:
            question_msgs += 1
        if DEMONSTRATED_CODE.search(text):
            code_msgs += 1
        if re.search(r"^\s*([-*]|\d+\.)\s", text, re.MULTILINE):
            list_msgs += 1
        skills = find_skills(text)
        has_code = bool(DEMONSTRATED_CODE.search(text))
        if OPINION.search(text) and skills:
            sent = next((s for s in split_sentences(text) if OPINION.search(s)), text)
            opinions.append(Evidence(str(msg.id), str(conv.id), conv.title,
                                     msg.source_timestamp.isoformat() if msg.source_timestamp else None,
                                     truncate(sent, 240), "opinion"))
        # Signals are attributed per sentence so that "my team mentioned GraphQL" doesn't become a
        # claim of experience; code in the message counts as demonstration for every skill in it.
        skill_signals: dict[str, set[str]] = {name: ({"demonstrated"} if has_code else set()) for name in skills}
        prose = DEMONSTRATED_CODE.sub(" ", re.sub(r"```.*?```", " ", text, flags=re.DOTALL))
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", prose):
            in_sentence = find_skills(sentence)
            if not in_sentence:
                continue
            sentence_signals: set[str] = set()
            if STATED.search(sentence):
                sentence_signals.add("stated")
            if DEBUGGING.search(sentence) or EXPLAINING.search(sentence):
                sentence_signals.add("demonstrated")
            if INTEREST.search(sentence):
                sentence_signals.add("interest")
            for name in in_sentence:
                skill_signals.setdefault(name, set()).update(sentence_signals)
        for name, count in skills.items():
            st = stats.setdefault(name, SubjectStats(subject=name))
            st.mentions += count
            st.conversations.add(str(conv.id))
            if msg.source_timestamp and (st.last_seen is None or msg.source_timestamp > st.last_seen):
                st.last_seen = msg.source_timestamp
            skill = skill_by_name(name)
            aliases = [name, *(skill.aliases if skill else ())]
            for sig in skill_signals.get(name) or {"mention"}:
                st.signal_convs[sig].add(str(conv.id))
                if len(st.evidence[sig]) < 6:
                    st.evidence[sig].append(
                        Evidence(str(msg.id), str(conv.id), conv.title,
                                 msg.source_timestamp.isoformat() if msg.source_timestamp else None,
                                 _excerpt(text, aliases), sig)
                    )
    claims: list[ClaimDraft] = []
    for name, st in stats.items():
        skill = skill_by_name(name)
        category = skill.category if skill else "General Technology"
        n_conv = len(st.conversations)
        demo = len(st.signal_convs.get("demonstrated", set()))
        stated = len(st.signal_convs.get("stated", set()))
        interest = len(st.signal_convs.get("interest", set()))
        bonus = _recency_bonus(st.last_seen)
        if stated:
            claims.append(ClaimDraft(
                "stated_experience", name, category,
                f"You have stated that you work with {name} (in {stated} conversation{'s' if stated > 1 else ''}). "
                "This is your own statement, not independently verified.",
                round(min(0.85, 0.45 + 0.1 * stated + bonus), 2),
                [e.as_dict() for e in st.evidence["stated"]], "evidence_backed"))
        if demo >= 2 or (demo >= 1 and n_conv >= 3):
            claims.append(ClaimDraft(
                "demonstrated_skill", name, category,
                f"You have demonstrated hands-on {name} work (code, debugging or explanations) across "
                f"{demo} conversation{'s' if demo > 1 else ''}.",
                round(min(0.95, 0.45 + 0.1 * demo + 0.03 * n_conv + bonus), 2),
                [e.as_dict() for e in st.evidence["demonstrated"]], "evidence_backed"))
        elif interest:
            claims.append(ClaimDraft(
                "emerging_interest", name, category,
                f"You are exploring {name} — you asked about it in {interest} conversation"
                f"{'s' if interest > 1 else ''}. This shows interest, not proven expertise.",
                round(min(0.6, 0.3 + 0.05 * interest + bonus), 2),
                [e.as_dict() for e in st.evidence["interest"]], "evidence_backed"))
        elif not stated:
            ev = st.evidence.get("demonstrated") or st.evidence.get("mention") or []
            claims.append(ClaimDraft(
                "unsupported_assumption", name, category,
                f"Possible familiarity with {name} (mentioned {st.mentions} time{'s' if st.mentions > 1 else ''}). "
                "Unverified hypothesis — confirm or remove.",
                0.15, [e.as_dict() for e in ev[:3]], "hypothesis"))
    if len(opinions) >= 2:
        claims.append(ClaimDraft(
            "opinion_pattern", "Recurring viewpoints", "Communication",
            f"Observed pattern: you frequently share opinions on technical choices ({len(opinions)} instances). "
            "Repetition is not treated as proof of belief — approve only the views you actually hold.",
            0.4, [e.as_dict() for e in opinions[:6]], "hypothesis"))
    if len(lengths) >= 3:
        median_words = int(statistics.median(lengths))
        traits = [f"median message length ~{median_words} words"]
        if code_msgs / len(lengths) > 0.2:
            traits.append("often shares code")
        if list_msgs / len(lengths) > 0.2:
            traits.append("uses structured lists")
        if question_msgs / len(lengths) > 0.5:
            traits.append("question-driven")
        sample = rows[: min(3, len(rows))]
        claims.append(ClaimDraft(
            "communication_style", "Writing style", "Communication",
            "Your writing style: " + ", ".join(traits) + ".",
            0.6,
            [Evidence(str(m.id), str(c.id), c.title, m.source_timestamp.isoformat() if m.source_timestamp else None,
                      truncate(redact_for_analysis(m.content), 160), "style_sample").as_dict() for m, c in sample],
            "evidence_backed"))
    claims.extend(memory_hypotheses(db, user, covered=set(stats)))
    return claims


def memory_hypotheses(db: Session, user: User, covered: set[str]) -> list[ClaimDraft]:
    """Hypotheses from Claude's memory notes — always unverified, never evidence, until the user approves them."""
    notes = load_user_messages(db, user, role=MEMORY_ROLE)
    found: dict[str, list[Evidence]] = defaultdict(list)
    work: list[Evidence] = []
    for msg, conv in notes:
        text = redact_for_analysis(msg.content)
        stamp = msg.source_timestamp.isoformat() if msg.source_timestamp else None
        heading, _, body = text.partition("\n")
        if heading.strip().lower() in WORK_SECTIONS and body.strip():
            work.append(Evidence(str(msg.id), str(conv.id), conv.title, stamp, truncate(body.strip(), 400), "claude_memory"))
        for name in find_skills(text):
            if name in covered or len(found[name]) >= 3:
                continue
            skill = skill_by_name(name)
            found[name].append(Evidence(str(msg.id), str(conv.id), conv.title, stamp,
                                        _excerpt(text, [name, *(skill.aliases if skill else ())]), "claude_memory"))
    claims = [
        ClaimDraft("unsupported_assumption", name, (s.category if (s := skill_by_name(name)) else "General Technology"),
                   f"Claude's memory notes say you work with or on {name}. These notes were written by Claude, not you, "
                   "so this is an unverified hypothesis — approve it only if it's true.",
                   0.2, [e.as_dict() for e in ev], "hypothesis")
        for name, ev in found.items()
    ]
    if work:
        claims.append(ClaimDraft(
            "unsupported_assumption", "Work context (Claude memory)", "Professional",
            f"Claude's memory notes describe your work as: “{work[0].excerpt}” Written by Claude, not you — approve it, "
            "or use Correct to put it in your own words.",
            0.3, [e.as_dict() for e in work[:2]], "hypothesis"))
    return claims


def validate_claim_integrity(claim_type: str, evidence: list[Any], verification_status: str) -> bool:
    """FR-021: every substantive claim has evidence or is labelled a hypothesis."""
    if verification_status in ("hypothesis", "rejected", "user_approved", "user_corrected"):
        return True
    return bool(evidence)
