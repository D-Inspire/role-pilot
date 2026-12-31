"""The tailored CV as structured sections (CVD-006), parsed from the Markdown the package builder writes.

Hiding or reordering sections changes rendering only — the package text (and the facts behind it) is untouched.
Sections the catalogue doesn't know (e.g. a heading the user typed) are kept, after the known ones.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.applications.cv_styles import SECTION_BY_HEADING


@dataclass
class Section:
    key: str
    title: str
    lines: list[str] = field(default_factory=list)


@dataclass
class CvDocument:
    name: str = ""
    title: str = ""
    contact: list[str] = field(default_factory=list)
    sections: list[Section] = field(default_factory=list)


def parse(markdown: str, fallback_name: str = "") -> CvDocument:
    doc = CvDocument()
    current: Section | None = None
    for raw in markdown.splitlines():
        line = raw.rstrip()
        if line.startswith("## "):
            title = line[3:].strip()
            key = SECTION_BY_HEADING.get(title.lower()) or "custom:" + re.sub(r"[^a-z0-9]+", "-", title.lower())
            current = Section(key, title)
            doc.sections.append(current)
        elif current is not None:
            current.lines.append(line)
        elif line.startswith("# "):
            doc.name = line[2:].strip()
        elif line.startswith("**") and line.endswith("**") and not doc.title:
            doc.title = line.strip("*").strip()
        elif line.strip():
            doc.contact.append(line.strip())
    doc.name = doc.name or fallback_name
    for s in doc.sections:
        while s.lines and not s.lines[-1].strip():
            s.lines.pop()
        while s.lines and not s.lines[0].strip():
            s.lines.pop(0)
    doc.sections = [s for s in doc.sections if s.lines]
    return doc


def arrange(doc: CvDocument, style: dict[str, Any]) -> list[Section]:
    """Sections in the user's order, without hidden ones; unknown sections keep their place at the end."""
    order = {k: i for i, k in enumerate(style["section_order"])}
    hidden = set(style["hidden_sections"])
    known = sorted((s for s in doc.sections if s.key in order and s.key not in hidden), key=lambda s: order[s.key])
    return known + [s for s in doc.sections if s.key not in order]
