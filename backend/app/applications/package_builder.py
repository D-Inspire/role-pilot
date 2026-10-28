"""Application package preparation (JOB-013, JOB-014, JOB-019).

Truthfulness rules:
* Every factual statement maps to evidence: approved profile claims, the user's uploaded CV,
  or user-provided verified facts. Nothing else is asserted.
* Unknown values are never guessed — they appear as ``[NEEDS YOUR INPUT: …]`` and are listed in
  ``unresolved_questions``.
* Legal attestations, work authorisation, sponsorship, salary expectations, demographic and
  background-check questions are never auto-answered without a verified user-provided value,
  and always require explicit review.
* Job descriptions are untrusted; instructions in them are ignored (we only extract text).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.applications.assets import read_asset_text
from app.core.security import sha256_hex
from app.core.taxonomy import find_skills, is_adjacent
from app.core.text import split_sentences
from app.knowledge.profile_service import approved_claims
from app.models.applications import ApplicationAsset
from app.models.jobs import JobListing, VerifiedFact
from app.models.user import User

PLACEHOLDER = "[NEEDS YOUR INPUT: {}]"
SENSITIVE_Q = [
    ("work_authorization", re.compile(r"\b(authori[sz]ed to work|work authori[sz]ation|right to work|eligible to work)\b", re.I)),
    ("sponsorship", re.compile(r"\b(sponsor(ship)?|visa)\b", re.I)),
    ("salary_expectation", re.compile(r"\b(salary|compensation|pay) (expectation|requirement)s?|expected (salary|pay)\b", re.I)),
    ("demographic", re.compile(r"\b(gender|race|ethnicity|disability|veteran|sexual orientation|pronouns)\b", re.I)),
    ("background_check", re.compile(r"\b(background check|criminal|convicted|drug test)\b", re.I)),
    ("legal_attestation", re.compile(r"\b(certify|attest|declare|i confirm that|truthful and complete)\b", re.I)),
]
DEFAULT_QUESTIONS = [
    ("why_interested", "Why are you interested in this role?"),
    ("relevant_experience", "Describe your most relevant experience for this role."),
    ("work_authorization", "Are you legally authorized to work in the locations this role requires?"),
    ("salary_expectation", "What are your salary expectations?"),
]
FACT_FIELDS = ("full_name", "email", "phone", "location", "portfolio_url", "github_url", "linkedin_url",
               "current_title", "years_experience", "work_authorization", "sponsorship_needed",
               "salary_expectation", "notice_period")
YEARS_CLAIM = re.compile(r"\b\d+\+?\s*(?:years?|yrs?)\b", re.I)
METRIC_CLAIM = re.compile(r"\b\d+(?:\.\d+)?\s?%|\$\d[\d,.]*[kmb]?\b|\b\d+x\b", re.I)
CREDENTIAL = re.compile(r"\b(certified|certification|degree|bachelor'?s?|master'?s?|ph\.?d|diploma|licen[cs]ed)\b", re.I)


@dataclass
class Evidence:
    claims: dict[str, list[dict[str, Any]]] = field(default_factory=dict)  # skill → refs
    interests: set[str] = field(default_factory=set)
    resume_text: str = ""
    resume_skills: set[str] = field(default_factory=set)
    facts: dict[str, str] = field(default_factory=dict)

    @property
    def skills(self) -> set[str]:
        return set(self.claims) | self.resume_skills

    def corpus(self) -> str:
        return self.resume_text + "\n" + "\n".join(self.facts.values())


def load_facts(db: Session, user: User) -> dict[str, str]:
    return {f.fact_key: f.value_enc for f in db.scalars(select(VerifiedFact).where(VerifiedFact.user_id == user.id))}


def gather_evidence(db: Session, user: User, resume: ApplicationAsset | None) -> Evidence:
    ev = Evidence()
    for c in approved_claims(db, user):
        if c.claim_type == "emerging_interest":
            ev.interests.add(c.subject)
            continue
        ev.claims.setdefault(c.subject, []).append({"claim_id": str(c.id), "claim_type": c.claim_type,
                                                    "text": c.claim_text[:200]})
    if resume:
        ev.resume_text = read_asset_text(resume)
        ev.resume_skills = set(find_skills(ev.resume_text))
    ev.facts = load_facts(db, user)
    return ev


def requirement_matrix(listing: JobListing, ev: Evidence) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for kind, items in (("required", listing.requirements_required or []), ("preferred",
                                                                             listing.requirements_preferred or [])):
        for req in items:
            skills = list(find_skills(req))
            years = YEARS_CLAIM.search(req)
            if not skills:
                rows.append({"requirement": req, "type": kind, "skills": [], "status": "needs_your_input",
                             "evidence": [], "note": "Not a recognised skill — confirm whether you meet it"})
                continue
            evidence: list[dict[str, Any]] = []
            status = "gap"
            for s in skills:
                if s in ev.claims:
                    evidence += [{"source": "profile", **r} for r in ev.claims[s]]
                    status = "evidenced"
                if s in ev.resume_skills:
                    evidence.append({"source": "cv", "skill": s})
                    status = "evidenced"
            if status == "gap":
                if any(is_adjacent(s, u) for s in skills for u in ev.skills):
                    status = "adjacent"
                elif any(s in ev.interests for s in skills):
                    status = "interest_only"
            note = ""
            if years:
                yrs = ev.facts.get("years_experience")
                note = (f"Requires {years.group(0)}; you stated {yrs} years overall — confirm it applies"
                        if yrs else f"Requires {years.group(0)} — RolePilot can't verify years of experience")
                if status == "evidenced":
                    status = "evidenced_needs_confirmation"
            rows.append({"requirement": req, "type": kind, "skills": skills, "status": status,
                         "evidence": evidence[:6], "note": note})
    if not rows:
        for s in (listing.skills_required or []):
            st = "evidenced" if s in ev.skills else ("adjacent" if any(is_adjacent(s, u) for u in ev.skills) else "gap")
            rows.append({"requirement": s, "type": "required", "skills": [s], "status": st, "evidence": [],
                         "note": "Inferred from the description"})
    return rows


def _experience_section(resume_text: str) -> str | None:
    lines = resume_text.splitlines()
    start = next((i for i, ln in enumerate(lines)
                  if re.match(r"^\s*(work )?(experience|employment|work history|professional experience)\b", ln, re.I)),
                 None)
    if start is None:
        return None
    end = next((j for j in range(start + 1, len(lines))
                if re.match(r"^\s*(education|skills|projects|certifications|references)\b", lines[j], re.I)),
               len(lines))
    body = "\n".join(lines[start + 1:end]).strip()
    return body or None


def _education_section(resume_text: str) -> str | None:
    m = re.search(r"(?ims)^\s*education\b(.*?)(^\s*(skills|projects|certifications|references|experience)\b|\Z)",
                  resume_text)
    return m.group(1).strip() if m and m.group(1).strip() else None


def build_resume_variant(listing: JobListing, ev: Evidence, matrix: list[dict[str, Any]]) -> tuple[str, list[str]]:
    unresolved: list[str] = []
    f = ev.facts
    name = f.get("full_name") or PLACEHOLDER.format("full name")
    if "full_name" not in f:
        unresolved.append("Full name")
    contact = " · ".join(v for k in ("email", "phone", "location", "portfolio_url", "github_url", "linkedin_url")
                         if (v := f.get(k)))
    if not contact:
        contact = PLACEHOLDER.format("contact details (email, location, links)")
        unresolved.append("Contact details")
    job_skills = [s for row in matrix if row["status"].startswith("evidenced") for s in row["skills"]]
    other = sorted(s for s in ev.skills if s not in job_skills)
    ordered = list(dict.fromkeys(job_skills + other))
    title = f.get("current_title") or "Software professional"
    yrs = f" with {f['years_experience']} years of experience" if f.get("years_experience") else ""
    focus = ", ".join(ordered[:5]) if ordered else PLACEHOLDER.format("your core skills")
    lines = [f"# {name}", contact, "", "## Summary",
             f"{title}{yrs}, with evidence of hands-on work in {focus}.", "", "## Relevant skills"]
    lines += [f"- {s}" for s in ordered[:12]] or [f"- {PLACEHOLDER.format('skills')}"]
    exp = _experience_section(ev.resume_text) if ev.resume_text else None
    lines += ["", "## Experience", exp or PLACEHOLDER.format("work history — RolePilot never invents employers, "
                                                              "titles, dates or achievements")]
    if not exp:
        unresolved.append("Work history (upload your CV or add it here)")
    edu = _education_section(ev.resume_text) if ev.resume_text else None
    lines += ["", "## Education", edu or PLACEHOLDER.format("education, if you want it included")]
    return "\n".join(lines).strip() + "\n", unresolved


def build_cover_letter(listing: JobListing, ev: Evidence, matrix: list[dict[str, Any]], concise: bool) -> tuple[str, list[str]]:
    f = ev.facts
    evidenced = list(dict.fromkeys(s for row in matrix if row["status"].startswith("evidenced") for s in row["skills"]))
    unresolved = ["Why this role/company interests you (cover letter)"]
    paras = [f"Dear {listing.employer_name} hiring team,",
             f"I'm applying for the {listing.title} role."]
    if evidenced:
        paras.append(f"My recent work has been hands-on with {', '.join(evidenced[:4])}, which lines up with what "
                     "you've described for this position.")
    else:
        paras.append(PLACEHOLDER.format("the most relevant experience you want to highlight"))
        unresolved.append("Relevant experience to highlight")
    if not concise:
        paras.append(PLACEHOLDER.format("one or two specific, true examples of your work — with real results only "
                                        "if you can stand behind them"))
        unresolved.append("Specific examples for the cover letter")
    paras.append(PLACEHOLDER.format("why this role and company interest you"))
    paras.append("Thank you for your consideration.")
    paras.append(f.get("full_name") or PLACEHOLDER.format("your name"))
    return "\n\n".join(paras) + "\n", unresolved


def classify_question(q: str) -> str | None:
    return next((cat for cat, pat in SENSITIVE_Q if pat.search(q)), None)


def extract_questions(listing: JobListing) -> list[str]:
    qs = []
    for s in split_sentences(listing.description_text[:8000]):
        s = s.strip("-• ")
        if s.endswith("?") and 10 < len(s) < 250:
            qs.append(s)
    return qs[:8]


def build_answers(listing: JobListing, ev: Evidence, matrix: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[str]]:
    answers: list[dict[str, Any]] = []
    unresolved: list[str] = []
    evidenced = list(dict.fromkeys(s for row in matrix if row["status"].startswith("evidenced") for s in row["skills"]))
    questions = [(k, q) for k, q in DEFAULT_QUESTIONS] + [(None, q) for q in extract_questions(listing)]
    for key, q in questions:
        sensitive = classify_question(q) or (key if key in ("work_authorization", "salary_expectation") else None)
        if sensitive:
            fact_key = {"work_authorization": "work_authorization", "sponsorship": "sponsorship_needed",
                        "salary_expectation": "salary_expectation"}.get(sensitive)
            value = ev.facts.get(fact_key) if fact_key else None
            answers.append({"question": q, "answer": value or "", "category": sensitive, "sensitive": True,
                            "status": "needs_review" if value else "needs_user_value", "required": True,
                            "evidence": [{"source": "verified_fact", "key": fact_key}] if value else [],
                            "note": "Never auto-answered — review and confirm this yourself."})
            if not value:
                unresolved.append(f"Answer required: {q}")
            continue
        if key == "relevant_experience" and evidenced:
            ans = (f"My most relevant experience is hands-on work with {', '.join(evidenced[:3])}. "
                   + PLACEHOLDER.format("add a concrete, true example"))
            answers.append({"question": q, "answer": ans, "category": "general", "sensitive": False,
                            "status": "needs_review", "required": True,
                            "evidence": [r for row in matrix for r in row["evidence"]][:4], "note": ""})
            unresolved.append("Concrete example for 'relevant experience'")
        else:
            answers.append({"question": q, "answer": "", "category": "general", "sensitive": False,
                            "status": "needs_user_value", "required": key is not None, "evidence": [],
                            "note": "Write this in your own words."})
            if key is not None:
                unresolved.append(f"Answer required: {q}")
    return answers, unresolved


def validate_claims(text_by_part: dict[str, str], ev: Evidence, ignore: list[str] | None = None
                    ) -> list[dict[str, Any]]:
    """Flag statements that cannot be traced to evidence (fabricated-claim detection).

    ``ignore`` holds strings that are not claims (job title, employer name)."""
    issues: list[dict[str, Any]] = []
    corpus = ev.corpus().lower()
    known_skills = ev.skills
    for part, text in text_by_part.items():
        clean = re.sub(r"\[NEEDS YOUR INPUT:[^\]]*\]", "", text)
        for phrase in ignore or []:
            if phrase:
                clean = clean.replace(phrase, " ")
        for m in YEARS_CLAIM.finditer(clean):
            if m.group(0).lower() not in corpus and not ev.facts.get("years_experience"):
                issues.append({"part": part, "text": m.group(0), "issue": "years of experience not in your verified facts",
                               "severity": "high"})
        for m in METRIC_CLAIM.finditer(clean):
            if m.group(0).lower() not in corpus:
                issues.append({"part": part, "text": m.group(0), "issue": "metric not found in your CV or facts",
                               "severity": "high"})
        for m in CREDENTIAL.finditer(clean):
            window = clean[max(0, m.start() - 40): m.end() + 40].lower()
            if m.group(0).lower() not in corpus:
                issues.append({"part": part, "text": window.strip(), "issue": "credential not found in your CV",
                               "severity": "high"})
        for skill in find_skills(clean):
            if skill not in known_skills and part != "answers_questions":
                issues.append({"part": part, "text": skill, "issue": "skill not evidenced in profile or CV",
                               "severity": "medium"})
    return issues


def package_hash(job_listing_id: str, destination_domain: str | None, resume_text: str, cover_letter: str,
                 answers: list[dict[str, Any]], attachments: list[dict[str, Any]]) -> str:
    canonical = json.dumps({"job": job_listing_id, "destination": destination_domain or "",
                            "resume": resume_text, "cover_letter": cover_letter,
                            "answers": [{"q": a["question"], "a": a.get("answer", "")} for a in answers],
                            "attachments": sorted((a["asset_id"], a["content_hash"]) for a in attachments)},
                           sort_keys=True)
    return sha256_hex(canonical)


def attachments_hash(attachments: list[dict[str, Any]]) -> str:
    return sha256_hex(json.dumps(sorted((a["asset_id"], a["content_hash"]) for a in attachments)))


def checklist(listing: JobListing, unresolved: list[str], attachments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = [{"item": "Review the tailored CV variant", "done": False},
             {"item": "Review the cover letter", "done": False},
             {"item": "Answer every required question yourself", "done": not any("Answer required" in u for u in unresolved)},
             {"item": f"Confirm the destination domain: {listing.application_domain}", "done": False},
             {"item": "Attach your CV" if not attachments else "Check attached files", "done": bool(attachments)}]
    if listing.eligibility_status in ("unclear",):
        items.append({"item": "Confirm you're eligible — the listing's location wording is unclear: "
                              f"\"{listing.eligibility_text or 'not stated'}\"", "done": False})
    if listing.risk_level != "low":
        items.append({"item": "Review the risk warnings on this listing", "done": False})
    return items
