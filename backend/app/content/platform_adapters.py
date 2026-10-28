"""Platform content rules (FR-043, §10.1). Limits reflect platform documentation at the time of
writing; re-verify before production (see docs/SOURCE_VALIDATION.md)."""

from __future__ import annotations

import re
from dataclasses import dataclass

URL = re.compile(r"https?://\S+")


@dataclass(frozen=True)
class PlatformRules:
    name: str
    max_chars: int
    targets: dict[str, int]  # length preset → target characters
    max_hashtags: int
    supports_threads: bool
    style: str


RULES: dict[str, PlatformRules] = {
    "linkedin": PlatformRules("linkedin", 3000, {"short": 500, "medium": 1200, "long": 2200}, 3, False,
                              "professional insight, short paragraphs, one clear takeaway, a discussion question"),
    "facebook": PlatformRules("facebook", 63206, {"short": 400, "medium": 900, "long": 1600}, 2, False,
                              "accessible, community-oriented, practical example, plain language"),
    "x": PlatformRules("x", 280, {"short": 280, "medium": 560, "long": 1400}, 2, True,
                       "concise commentary; split into a numbered thread when longer than one post"),
}


def x_weighted_length(text: str) -> int:
    """X counts each URL as 23 characters."""
    urls = URL.findall(text)
    stripped = URL.sub("", text)
    return len(stripped) + 23 * len(urls)


def split_thread(text: str, limit: int = 280, max_parts: int = 8) -> list[str]:
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n|\n", text) if p.strip()]
    parts: list[str] = []
    current = ""
    budget = limit - 6  # room for " 1/8"
    for para in paragraphs:
        candidate = f"{current}\n{para}".strip() if current else para
        if x_weighted_length(candidate) <= budget:
            current = candidate
            continue
        if current:
            parts.append(current)
        while x_weighted_length(para) > budget:
            cut = para.rfind(" ", 0, budget)
            cut = cut if cut > 0 else budget
            parts.append(para[:cut].strip())
            para = para[cut:].strip()
        current = para
    if current:
        parts.append(current)
    parts = parts[:max_parts]
    n = len(parts)
    return [f"{p} {i + 1}/{n}" if n > 1 else p for i, p in enumerate(parts)]


def character_count(platform: str, content: str, thread_parts: list[str] | None = None) -> dict[str, int]:
    if platform == "x":
        parts = thread_parts or [content]
        return {"total": sum(x_weighted_length(p) for p in parts), "max_part": max(x_weighted_length(p) for p in parts),
                "limit": 280, "parts": len(parts)}
    return {"total": len(content), "limit": RULES[platform].max_chars, "parts": 1, "max_part": len(content)}


def validate(platform: str, content: str, hashtags: list[str], thread_parts: list[str] | None = None) -> list[str]:
    if platform not in RULES:
        return [f"Unsupported platform '{platform}'"]
    rules = RULES[platform]
    issues: list[str] = []
    if not content.strip():
        issues.append("Content is empty")
    if platform == "x":
        for i, part in enumerate(thread_parts or [content]):
            if x_weighted_length(part) > 280:
                issues.append(f"Post {i + 1} exceeds 280 characters")
        if thread_parts and len(thread_parts) > 8:
            issues.append("Thread longer than 8 posts")
    elif len(content) > rules.max_chars:
        issues.append(f"Content exceeds {rules.max_chars} characters")
    if len(hashtags) > rules.max_hashtags:
        issues.append(f"More than {rules.max_hashtags} hashtags")
    return issues
