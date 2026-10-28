"""Natural-language commands → typed, validated action plans (JOB-011/012, §B.9.1).

The parser is deterministic and *only proposes*. It never grants permission: every proposal is
evaluated by the backend policy engine, and a model-generated flag such as ``allowed=true`` is
never accepted. Discover/prepare commands never imply submission. Ambiguity → a clarification
question, not a guess. Command text is user input but is still length-limited and never executed.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.core.taxonomy import find_skills
from app.jobs.normalization import COUNTRY_REGIONS, REGION_ALIASES

JOB_REF = re.compile(r"\bJ-?\s?(\d{1,7})\b", re.IGNORECASE)
TOP_N = re.compile(r"\btop\s+(\d{1,3})\b", re.IGNORECASE)

HIGH_IMPACT = {"confirm_submit", "request_submit", "pause_publishing", "pause_job_applications"}


@dataclass
class ParsedCommand:
    intent: str
    confidence: float
    target_job_ref: str | None = None
    parameters: dict[str, Any] = field(default_factory=dict)
    required_inputs: list[str] = field(default_factory=list)
    clarification_question: str | None = None
    confirmation_required: bool = False

    @property
    def proposed_action(self) -> dict[str, Any]:
        return {"action": self.intent, "parameters": self.parameters, "target_job_ref": self.target_job_ref}


def _regions_in(text: str) -> list[str]:
    lowered = f" {text.lower()} "
    found = [r for r, aliases in REGION_ALIASES.items() if any(a in lowered for a in aliases)]
    for country in COUNTRY_REGIONS:
        if country in lowered and country.replace(" ", "_") not in found:
            found.append(country.replace(" ", "_"))
    return found


def parse(text: str) -> ParsedCommand:
    raw = (text or "").strip()[:500]
    t = raw.lower()
    ref_m = JOB_REF.search(raw)
    ref = f"J-{ref_m.group(1)}" if ref_m else None
    if not raw:
        return ParsedCommand("unknown", 0.0, clarification_question="What would you like me to do?")

    # --- stop / pause (high impact; still only a proposal) ---------------------------------
    if re.search(r"\b(stop|pause|halt|kill)\b.*\b(job )?applications?\b", t) or "stop applying" in t:
        return ParsedCommand("pause_job_applications", 0.95, parameters={"scope": "submissions"},
                             confirmation_required=True)
    if re.search(r"\b(stop|pause)\b.*\b(job search|discovery|searching)\b", t):
        return ParsedCommand("pause_job_discovery", 0.9, parameters={"scope": "discovery"})
    if re.search(r"\b(pause|stop)\b.*\b(publishing|posting|automation|posts)\b", t):
        return ParsedCommand("pause_publishing", 0.9, confirmation_required=True)

    # --- confirm & submit: requires an explicit job reference ------------------------------
    if re.search(r"\b(confirm)\b.*\b(submit|application|apply)\b|\bconfirm and submit\b", t):
        if not ref:
            return ParsedCommand("confirm_submit", 0.6, required_inputs=["job_ref"], confirmation_required=True,
                                 clarification_question="Which job should I confirm? Give the job ID, e.g. J-123.")
        return ParsedCommand("confirm_submit", 0.9, ref, confirmation_required=True)
    if re.search(r"\b(apply|submit)\b", t) and not re.search(r"\b(prepare|draft|find|search|show)\b", t):
        if not ref:
            q = ("Generic commands like 'apply to the best jobs' can't authorise a submission. Which single job "
                 "(e.g. J-123) do you want to review for submission?")
            return ParsedCommand("request_submit", 0.5, required_inputs=["job_ref"], confirmation_required=True,
                                 clarification_question=q)
        return ParsedCommand("request_submit", 0.85, ref, confirmation_required=True)

    # --- prepare / revise ---------------------------------------------------------------------
    if re.search(r"\b(prepare|draft|create|build)\b.*\b(application|package|cv|resume|cover letter)\b", t):
        if not ref:
            return ParsedCommand("prepare_application", 0.6, required_inputs=["job_ref"],
                                 clarification_question="Which job should I prepare an application for (e.g. J-123)?")
        return ParsedCommand("prepare_application", 0.95, ref)
    if re.search(r"\b(revise|rewrite|edit|shorten|make)\b.*\b(cover letter|cv|resume|package|answers?)\b", t):
        instr = "concise" if re.search(r"\b(concise|shorter|brief|tighter|shorten)\b", t) else raw
        return ParsedCommand("revise_package", 0.85 if ref else 0.7, ref, parameters={"instruction": instr},
                             required_inputs=[] if ref else ["job_ref_if_multiple"])

    # --- exclusions ---------------------------------------------------------------------------------
    if re.search(r"\b(exclude|hide|filter out|no more|skip)\b", t):
        terms: list[str] = []
        if "unpaid" in t:
            terms.append("unpaid")
        if re.search(r"upfront (payment|fee)|pay(ing)? to apply|registration fee", t):
            terms += ["registration fee", "upfront payment", "training fee"]
        m = re.search(r"\b(?:exclude|hide|skip)\s+(?:jobs?\s+(?:from|at)\s+)?([a-z0-9 .&-]{2,60})$", t)
        employers = []
        if re.search(r"\b(from|at)\b", t) and m:
            employers.append(m.group(1).strip())
        if not terms and not employers and m:
            terms.append(m.group(1).strip())
        if not terms and not employers:
            return ParsedCommand("add_exclusions", 0.4, clarification_question="What should I exclude?")
        return ParsedCommand("add_exclusions", 0.9, parameters={"exclude_terms": terms, "blocked_employers": employers})

    # --- save / dismiss ----------------------------------------------------------------------------
    if re.search(r"\b(save|shortlist|bookmark)\b", t) and ref:
        return ParsedCommand("save_job", 0.9, ref)
    if re.search(r"\b(dismiss|not interested|reject)\b", t) and ref:
        return ParsedCommand("dismiss_job", 0.9, ref)

    # --- show / list -----------------------------------------------------------------------------------
    n_m = TOP_N.search(t)
    if re.search(r"\b(show|list|top|best)\b", t) and re.search(r"\b(jobs?|matches|roles?|top)\b", t):
        params: dict[str, Any] = {"limit": int(n_m.group(1)) if n_m else 10}
        regions = _regions_in(t)
        if regions:
            params["eligible_for"] = regions
        skills = list(find_skills(raw))
        if skills:
            params["skills"] = skills
        return ParsedCommand("show_jobs", 0.9, parameters=params)

    # --- find / discover (never implies applying) -----------------------------------------
    if re.search(r"\b(find|search|look for|discover|get)\b", t) and re.search(r"\b(jobs?|roles?|positions?|work)\b", t):
        skills = list(find_skills(raw))
        params = {"terms": skills or [w for w in re.findall(r"[a-z+#.]{3,}", t)
                                      if w not in {"find", "search", "remote", "jobs", "job", "roles", "for", "look",
                                                   "worldwide", "the", "and", "positions", "that", "accept"}][:4],
                  "remote_only": "remote" in t}
        regions = _regions_in(t)
        if regions:
            params["eligible_for"] = regions
        return ParsedCommand("find_jobs", 0.9, parameters=params)

    if re.search(r"\b(run|refresh)\b.*\b(search|discovery|now)\b", t):
        return ParsedCommand("find_jobs", 0.8, parameters={"terms": [], "remote_only": True})

    return ParsedCommand("unknown", 0.2, clarification_question=(
        "I didn't understand that. Try: 'Find remote React jobs', 'Show the top 10', "
        "'Prepare an application for J-123', or 'Stop job applications'."))
