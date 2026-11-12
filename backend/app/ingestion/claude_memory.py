"""Parser for Claude's ``memories.json`` (part of the newer split export).

``{conversations_memory: str, project_memories: {project_uuid: str}, memory_files: [{path, content, updated_at}]}``

Memory notes are written *by Claude about the user*, not by the user, so every note is stored with role ``memory``.
Claim extraction never treats them as evidence — they can only produce labelled hypotheses — and drafting only
quotes the user's own messages. The summary is split by its bold section headings so the usual privacy filters can
exclude a single section (e.g. personal context) without dropping the whole summary.
"""

from __future__ import annotations

import re
from typing import Any

from app.core.text import content_hash
from app.ingestion.parser import ParsedConversation, ParsedMessage, ParseReport, to_datetime

MEMORY_ROLE = "memory"
MEMORY_ID_PREFIX = "memory:"
WORK_SECTIONS = ("work context",)  # summary sections that describe the user's work (used for a profile hypothesis)
_SECTION_HEADING = re.compile(r"^\s*\*\*(.+?)\*\*\s*$")


def is_memory_export(payload: Any) -> bool:
    return isinstance(payload, dict) and any(
        k in payload for k in ("conversations_memory", "project_memories", "memory_files"))


def split_sections(text: str) -> list[tuple[str, str]]:
    """``**Heading**`` lines start a new section; text before the first heading is an untitled section."""
    sections: list[tuple[str, list[str]]] = [("", [])]
    for line in text.splitlines():
        m = _SECTION_HEADING.match(line)
        if m:
            sections.append((m.group(1).strip(), []))
        else:
            sections[-1][1].append(line)
    return [(h, "\n".join(body).strip()) for h, body in sections if "\n".join(body).strip()]


def _note(ext_id: str, title: str, text: str, max_chars: int, report: ParseReport,
          timestamp: Any = None, heading: str = "") -> ParsedMessage | None:
    text = text.strip()
    if not text:
        return None
    if len(text) > max_chars:
        report.warnings.append(f"Truncated oversized memory note {title[:60]}")
        text = text[:max_chars]
    # The id includes a content hash so an updated memory note is added on re-import instead of skipped.
    return ParsedMessage(external_id=f"{ext_id}:{content_hash(heading, text)[:16]}", role=MEMORY_ROLE,
                         content=f"{heading}\n{text}" if heading else text, timestamp=to_datetime(timestamp))


def parse(payload: Any, max_chars: int) -> ParseReport:
    report = ParseReport(provider="claude")
    summary = payload.get("conversations_memory")
    if isinstance(summary, str) and summary.strip():
        cid = f"{MEMORY_ID_PREFIX}summary"
        messages = [m for i, (heading, body) in enumerate(split_sections(summary))
                    if (m := _note(f"{cid}:{i}", "summary", body, max_chars, report, heading=heading))]
        report.conversations.append(ParsedConversation(cid, "Claude memory — summary", None, None, messages))
    projects = payload.get("project_memories")
    if isinstance(projects, dict):
        for pid, text in projects.items():
            if not isinstance(text, str):
                report.rejected.append({"index": str(pid)[:60], "reason": "project memory is not text"})
                continue
            cid = f"{MEMORY_ID_PREFIX}project:{pid}"
            note = _note(cid, "project notes", text, max_chars, report)
            if note:
                report.conversations.append(ParsedConversation(cid[:255], "Claude memory — project notes", None, None, [note]))
    files = payload.get("memory_files")
    if isinstance(files, list):
        for idx, f in enumerate(files):
            if not isinstance(f, dict) or not isinstance(f.get("content"), str):
                report.rejected.append({"index": idx, "reason": "memory file without text content"})
                continue
            path = str(f.get("path") or f"note-{idx}")
            cid = f"{MEMORY_ID_PREFIX}file:{path}"
            note = _note(cid, path, f["content"], max_chars, report, timestamp=f.get("updated_at"))
            if note:
                name = path.rstrip("/").rsplit("/", 1)[-1] or path
                report.conversations.append(ParsedConversation(
                    cid[:255], f"Claude memory — {name}"[:500], None, to_datetime(f.get("updated_at")), [note]))
    return report
