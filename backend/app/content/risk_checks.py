"""Writing-quality, factual and risk checks (§10.3, FR-053, FR-061).

These checks *find problems*; passing them is not proof that a claim is true.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse

from app.content import platform_adapters
from app.core.taxonomy import find_skills
from app.core.text import shingles, similarity, split_sentences
from app.ingestion.filters import classify
from app.research.verification import NUMBER, claim_supported

PERSONAL_CLAIM = re.compile(
    r"\b(i(?:'ve| have)? (?:built|led|shipped|launched|founded|managed|created|designed|implemented|migrated|"
    r"deployed|worked|been working|used|scaled|grew|increased|reduced|saved|seen|run into)|i work|i use|i learned|"
    r"taught me|"
    r"my own|my hands-on|in my (?:work|experience|"
    r"role|job|team|company)|my team|our team|at my (?:company|job)|we (?:built|shipped|migrated|launched)|"
    r"years? of experience|i'm a|i am a|as a (?:senior|lead|principal|staff)|my clients?|i was promoted)\b",
    re.IGNORECASE,
)
QUANTIFIED_PERSONAL = re.compile(
    r"\b(\d+\+?\s+years?|team of \d+|\d+%|\d+x|\$\d[\d,.]*[kmb]?|\d[\d,]*\s+(?:users|customers|clients|engineers))\b",
    re.IGNORECASE,
)
FACTUAL_MARKERS = re.compile(r"\b(according to|announced|released|reported|study|survey|research shows|"
                             r"launched|introduced|data shows|percent)\b|\d+%", re.IGNORECASE)
MISLEADING_CERTAINTY = re.compile(r"\b(guaranteed?|always works|never fails|100% (?:safe|secure|accurate)|"
                                  r"proven to|zero risk|the only way|everyone (?:is|should)|definitely will)\b",
                                  re.IGNORECASE)
CLICKBAIT = re.compile(r"\b(you won'?t believe|shocking|this one trick|nobody is talking about|game[- ]changer|"
                       r"insane|mind[- ]blowing|revolutionary)\b", re.IGNORECASE)
BREAKING = re.compile(r"\b(breaking|just in|developing story)\b", re.IGNORECASE)
SENSITIVE = re.compile(r"\b(election|politic|religio|abortion|layoffs?|lawsuit|diagnos|medical advice|"
                       r"investment advice|stock tip|immigration|weapon)\w*", re.IGNORECASE)
CITATION = re.compile(r"\[\d+\]")


@dataclass
class CheckResult:
    check: str
    status: str  # pass | warn | fail
    detail: str

    def as_dict(self) -> dict[str, str]:
        return {"check": self.check, "status": self.status, "detail": self.detail}


@dataclass
class RiskReport:
    results: list[CheckResult] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)
    risk_level: str = "low"
    approval_requirement: str = "manual_required"
    verification_status: str = "passed"
    uses_personal_claims: bool = False

    def as_results(self) -> list[dict[str, Any]]:
        return [r.as_dict() for r in self.results] + [
            {"check": "note", "status": "info",
             "detail": "Automated checks find problems; they are not proof that claims are true."}]


def run_checks(
    *,
    platform: str,
    hook: str,
    content: str,
    hashtags: list[str],
    thread_parts: list[str],
    sources: list[dict[str, Any]],
    personal_subjects: set[str],
    previous_texts: list[str],
    tone: str,
    breaking_allowed: bool,
    uncertainty_flags: list[str],
) -> RiskReport:
    rep = RiskReport()
    full = f"{hook}\n{content}"
    source_texts = [f"{s.get('title', '')} {s.get('excerpt', '')}" for s in sources]
    sentences = split_sentences(content)

    # 1 factual support
    unsupported = []
    for sent in sentences:
        if FACTUAL_MARKERS.search(sent) and not PERSONAL_CLAIM.search(sent):
            ok, _ = claim_supported(sent, source_texts)
            if not ok and not CITATION.search(sent):
                unsupported.append(sent[:120])
    if unsupported:
        rep.results.append(CheckResult("factual_support", "fail" if len(unsupported) > 1 else "warn",
                                       f"{len(unsupported)} factual statement(s) lack a supporting source: "
                                       + " | ".join(unsupported[:3])))
        rep.flags.append("unsupported_factual_claim")
    else:
        rep.results.append(CheckResult("factual_support", "pass", "Research-dependent statements are attributed"))

    # 2 dates & figures
    corpus = " ".join(source_texts)
    bad_numbers = []
    # URLs, [n] citations and thread numbering ("2/4") are not factual figures.
    scannable = re.sub(r"\b\d+/\d+\b", " ", CITATION.sub(" ", platform_adapters.URL.sub(" ", content)))
    for n in NUMBER.findall(scannable):
        n = n.strip(".,")
        if re.fullmatch(r"[1-9]", n) or re.fullmatch(r"\d+/\d+", n):
            continue
        if n not in corpus:
            bad_numbers.append(n)
    rep.results.append(CheckResult("dates_and_figures", "warn" if bad_numbers else "pass",
                                   f"Figures not found in sources: {', '.join(sorted(set(bad_numbers))[:6])}"
                                   if bad_numbers else "All figures appear in cited sources"))

    # 3 personal claim integrity (FR-047): first-person experience must map to approved evidence
    personal_sents = [s for s in split_sentences(full) if PERSONAL_CLAIM.search(s)]
    rep.uses_personal_claims = bool(personal_sents)
    fabricated = []
    for s in personal_sents:
        subjects = set(find_skills(s))
        if QUANTIFIED_PERSONAL.search(s) or not subjects or not subjects & personal_subjects:
            fabricated.append(s[:140])
    if fabricated:
        rep.results.append(CheckResult("personal_claim_integrity", "fail",
                                       "Personal claim(s) not supported by approved profile evidence: "
                                       + " | ".join(fabricated[:3])))
        rep.flags.append("unsupported_personal_claim")
    elif personal_sents:
        rep.results.append(CheckResult("personal_claim_integrity", "warn",
                                       "Uses personal experience backed by approved claims — human review required"))
        rep.flags.append("personal_experience")
    else:
        rep.results.append(CheckResult("personal_claim_integrity", "pass", "No personal experience claims"))

    # 4 originality / repetition
    max_sim = max((similarity(full, p) for p in previous_texts if p), default=0.0)
    trigram_counts = Counter(shingles(content, 3))
    repeated = [t for t, c in trigram_counts.items() if c >= 3]
    if max_sim >= 0.7 or repeated:
        rep.results.append(CheckResult("originality", "warn",
                                       f"Similarity to a previous draft {max_sim:.0%}" +
                                       (f"; repeated phrasing: {repeated[0]}" if repeated else "")))
        rep.flags.append("repetitive")
    else:
        rep.results.append(CheckResult("originality", "pass", f"Max similarity to previous drafts {max_sim:.0%}"))

    # 5 platform suitability
    issues = platform_adapters.validate(platform, content, hashtags, thread_parts)
    rep.results.append(CheckResult("platform_suitability", "fail" if issues else "pass",
                                   "; ".join(issues) if issues else f"Fits {platform} constraints"))

    # 6 clear central message
    if not hook.strip() or len(sentences) < 2:
        rep.results.append(CheckResult("central_message", "warn", "Needs a clear hook and at least two sentences"))
    else:
        rep.results.append(CheckResult("central_message", "pass", "Hook and supporting body present"))

    # 7 tone consistency
    hype = CLICKBAIT.findall(full)
    exclaims = full.count("!")
    if hype or exclaims > 2:
        rep.results.append(CheckResult("tone_consistency", "warn",
                                       f"Hype/clickbait wording for a '{tone}' tone: {', '.join(hype[:3]) or '!'}"))
        rep.flags.append("clickbait")
    else:
        rep.results.append(CheckResult("tone_consistency", "pass", f"Consistent with '{tone}' tone"))

    # 8 source link validity
    bad_links = []
    for src in sources:
        parsed = urlparse(str(src.get("url", "")))
        if parsed.scheme != "https" or not parsed.hostname:
            bad_links.append(str(src.get("url", ""))[:80])
        if src.get("injection_suspected"):
            bad_links.append(f"{parsed.hostname} (contains embedded instructions)")
    rep.results.append(CheckResult("source_links", "warn" if bad_links else "pass",
                                   f"Problem sources: {', '.join(bad_links[:3])}" if bad_links
                                   else f"{len(sources)} well-formed HTTPS source link(s)"))

    # 9 privacy / sensitive info exposure
    cats = [c for c in classify(full) if c in ("credentials", "contact_info", "financial", "government_id", "health")]
    if cats:
        rep.results.append(CheckResult("privacy_exposure", "fail", f"Possible sensitive data: {', '.join(cats)}"))
        rep.flags.append("privacy_exposure")
    else:
        rep.results.append(CheckResult("privacy_exposure", "pass", "No private or sensitive details detected"))

    # 10 publishing-policy compliance
    policy_issues = []
    if BREAKING.search(full) and not breaking_allowed:
        policy_issues.append("uses 'breaking' without recent multi-source evidence")
        rep.flags.append("unsupported_breaking_label")
    if MISLEADING_CERTAINTY.search(full):
        policy_issues.append("misleading certainty")
        rep.flags.append("misleading_certainty")
    if SENSITIVE.search(full):
        policy_issues.append("sensitive subject")
        rep.flags.append("sensitive_topic")
    status = "fail" if "unsupported_breaking_label" in rep.flags else ("warn" if policy_issues else "pass")
    rep.results.append(CheckResult("policy_compliance", status,
                                   "; ".join(policy_issues) if policy_issues else "No policy concerns"))
    if uncertainty_flags:
        rep.flags.append("uncertain_research")

    # Aggregate
    statuses = [r.status for r in rep.results]
    high = {"unsupported_personal_claim", "privacy_exposure", "unsupported_breaking_label", "sensitive_topic"}
    if high & set(rep.flags) or statuses.count("fail") >= 2:
        rep.risk_level = "high"
    elif "fail" in statuses or "warn" in statuses or rep.uses_personal_claims or "uncertain_research" in rep.flags:
        rep.risk_level = "medium"
    else:
        rep.risk_level = "low"
    rep.verification_status = "failed" if "fail" in statuses else ("warnings" if "warn" in statuses else "passed")
    needs_human = (rep.risk_level != "low" or rep.uses_personal_claims or "sensitive_topic" in rep.flags
                   or "uncertain_research" in rep.flags or rep.verification_status != "passed")
    rep.approval_requirement = "manual_required" if needs_human else "auto_eligible"
    rep.flags = sorted(set(rep.flags))
    return rep
