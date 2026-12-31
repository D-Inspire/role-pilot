"""CV designer catalogue and validation (PRD v1.2 CVD-001…010). The backend is the source of truth for every
template, palette, font and section; clients render whatever ``catalog()`` returns.

Colours are checked against the white page (WCAG AA): body and muted text ≥ 4.5:1, headings and accents ≥ 3:1.
A failing colour is rejected with the nearest darker shade that passes. Only known keys and ``#RRGGBB`` values are
accepted, so nothing user-supplied reaches the PDF renderer as markup.
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from app.core.errors import ValidationFailed

TEMPLATES: list[dict[str, Any]] = [
    {"key": "classic", "label": "Classic", "ats_friendly": True,
     "description": "One column, coloured section headings with a thin rule. Safe for every employer."},
    {"key": "modern", "label": "Modern", "ats_friendly": False,
     "description": "A tinted sidebar for contact details, skills and languages beside your experience."},
    {"key": "minimal", "label": "Minimal", "ats_friendly": True,
     "description": "Generous white space, light headings and no rules — quiet and elegant."},
    {"key": "ats", "label": "ATS-safe", "ats_friendly": True,
     "description": "Plain single column with standard headings, built to be read by applicant-tracking systems."},
]
PALETTES: list[dict[str, Any]] = [
    {"key": "emerald", "label": "Emerald",
     "colors": {"heading": "#1F2937", "accent": "#13805B", "text": "#1F2937", "muted": "#5A6370"}},
    {"key": "navy", "label": "Navy",
     "colors": {"heading": "#14213D", "accent": "#1D4E89", "text": "#1F2937", "muted": "#55606E"}},
    {"key": "slate", "label": "Slate",
     "colors": {"heading": "#1E293B", "accent": "#475569", "text": "#1E293B", "muted": "#5B6472"}},
    {"key": "teal", "label": "Teal",
     "colors": {"heading": "#134E4A", "accent": "#0F766E", "text": "#1F2937", "muted": "#55606E"}},
    {"key": "burgundy", "label": "Burgundy",
     "colors": {"heading": "#4A1D2B", "accent": "#8C2F39", "text": "#1F2937", "muted": "#5B5A63"}},
    {"key": "charcoal", "label": "Charcoal (mono)",
     "colors": {"heading": "#111827", "accent": "#374151", "text": "#111827", "muted": "#4B5563"}},
]
# Bundled, OFL-licensed fonts only (fonts/OFL-*.txt). Lato is also the fallback for characters a font lacks
# (e.g. Yoruba "Ọ", "Ṣ", "ẹ"), so names always render correctly.
FONTS: list[dict[str, Any]] = [
    {"key": "poppins", "label": "Poppins", "kind": "sans", "regular": "Poppins-Regular.ttf", "bold": "Poppins-SemiBold.ttf"},
    {"key": "lato", "label": "Lato", "kind": "sans", "regular": "Lato-Regular.ttf", "bold": "Lato-Bold.ttf"},
    {"key": "ptsans", "label": "PT Sans", "kind": "sans", "regular": "PTSans-Regular.ttf", "bold": "PTSans-Bold.ttf"},
    {"key": "ptserif", "label": "PT Serif", "kind": "serif", "regular": "PTSerif-Regular.ttf", "bold": "PTSerif-Bold.ttf"},
]
SECTIONS: list[dict[str, str]] = [
    {"key": "summary", "label": "Professional summary", "heading": "Professional Summary"},
    {"key": "skills", "label": "Skills", "heading": "Core Skills"},
    {"key": "highlights", "label": "Highlights", "heading": "Selected Highlights"},
    {"key": "achievements", "label": "Achievements", "heading": "Key Achievements"},
    {"key": "experience", "label": "Experience", "heading": "Professional Experience"},
    {"key": "education", "label": "Education", "heading": "Education"},
    {"key": "certifications", "label": "Certifications", "heading": "Certifications"},
    {"key": "languages", "label": "Languages", "heading": "Languages"},
]
COLOR_KEYS = ("heading", "accent", "text", "muted")
MIN_CONTRAST = {"text": 4.5, "muted": 4.5, "heading": 3.0, "accent": 3.0}
COLOR_LABELS = {"heading": "Headings", "accent": "Accent", "text": "Body text", "muted": "Secondary text"}
_HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")

TEMPLATE_KEYS = {t["key"] for t in TEMPLATES}
PALETTE_BY_KEY = {p["key"]: p for p in PALETTES}
FONT_BY_KEY = {f["key"]: f for f in FONTS}
SECTION_KEYS = [s["key"] for s in SECTIONS]
SECTION_BY_HEADING = {s["heading"].lower(): s["key"] for s in SECTIONS}

DEFAULT_STYLE: dict[str, Any] = {
    "template": "classic", "palette": "emerald", "colors": dict(PALETTE_BY_KEY["emerald"]["colors"]),
    "font": "poppins", "section_order": list(SECTION_KEYS), "hidden_sections": [],
}


# ---------------------------------------------------------------- colour maths (WCAG 2.x) ------------------
def _channel(c: float) -> float:
    c /= 255
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def to_hex(r: int, g: int, b: int) -> str:
    return f"#{r:02X}{g:02X}{b:02X}"


def contrast_on_white(hex_color: str) -> float:
    r, g, b = rgb(hex_color)
    lum = 0.2126 * _channel(r) + 0.7152 * _channel(g) + 0.0722 * _channel(b)
    return round(1.05 / (lum + 0.05), 2)


def nearest_passing(hex_color: str, minimum: float) -> str:
    """Darken step by step (keeping the hue) until the colour reaches ``minimum`` contrast on white."""
    r, g, b = rgb(hex_color)
    for i in range(101):
        f = 1 - i / 100
        cand = to_hex(round(r * f), round(g * f), round(b * f))
        if contrast_on_white(cand) >= minimum:
            return cand
    return "#000000"


def tint(hex_color: str, amount: float) -> tuple[int, int, int]:
    """Mix with white — for the Modern sidebar background (purely decorative, text never sits on a dark tint)."""
    r, g, b = rgb(hex_color)
    return tuple(round(255 - (255 - c) * amount) for c in (r, g, b))  # type: ignore[return-value]


# ---------------------------------------------------------------- validation ------------------------------
def validate(raw: dict[str, Any]) -> dict[str, Any]:
    """A complete, safe style from user input, or ``ValidationFailed`` with per-colour details."""
    template = raw.get("template") or DEFAULT_STYLE["template"]
    if template not in TEMPLATE_KEYS:
        raise ValidationFailed("Unknown CV template", code="invalid_cv_style")
    font = raw.get("font") or DEFAULT_STYLE["font"]
    if font not in FONT_BY_KEY:
        raise ValidationFailed("Unknown font", code="invalid_cv_style")
    palette = raw.get("palette")
    if palette is not None and palette not in PALETTE_BY_KEY:
        raise ValidationFailed("Unknown colour palette", code="invalid_cv_style")
    base = dict(PALETTE_BY_KEY[palette]["colors"] if palette else DEFAULT_STYLE["colors"])
    colors_in = raw.get("colors") or {}
    if not isinstance(colors_in, dict):
        raise ValidationFailed("Colours must be an object", code="invalid_cv_style")
    colors = {k: str(colors_in.get(k) or base[k]).upper() for k in COLOR_KEYS}
    if palette and any(colors[k] != base[k].upper() for k in COLOR_KEYS):
        palette = None  # edited colours make it a custom palette
    problems = []
    for key, value in colors.items():
        if not _HEX.match(value):
            raise ValidationFailed(f"{COLOR_LABELS[key]} must be a colour like #1F2937", code="invalid_cv_style")
        ratio = contrast_on_white(value)
        if ratio < MIN_CONTRAST[key]:
            problems.append({"field": key, "label": COLOR_LABELS[key], "value": value, "ratio": ratio,
                             "required": MIN_CONTRAST[key], "suggestion": nearest_passing(value, MIN_CONTRAST[key])})
    if problems:
        names = ", ".join(COLOR_LABELS[str(p["field"])].lower() for p in problems)
        raise ValidationFailed(f"Some colours are too light to read on white ({names}). Try the suggested shades.",
                               code="low_contrast", details={"problems": problems})
    order_in = raw.get("section_order") or SECTION_KEYS
    hidden_in = raw.get("hidden_sections") or []
    if not isinstance(order_in, list) or not isinstance(hidden_in, list) \
            or any(s not in SECTION_KEYS for s in [*order_in, *hidden_in]):
        raise ValidationFailed("Unknown CV section", code="invalid_cv_style")
    order = list(dict.fromkeys(order_in)) + [s for s in SECTION_KEYS if s not in order_in]
    hidden = [s for s in SECTION_KEYS if s in hidden_in]
    if len(hidden) == len(SECTION_KEYS):
        raise ValidationFailed("Keep at least one section visible", code="invalid_cv_style")
    return {"template": template, "palette": palette, "colors": colors, "font": font, "section_order": order,
            "hidden_sections": hidden}


def safe(style: dict[str, Any] | None) -> dict[str, Any]:
    """A stored style re-validated for rendering; anything unusable falls back to the default."""
    if not style:
        return json.loads(json.dumps(DEFAULT_STYLE))
    try:
        return validate(style)
    except ValidationFailed:
        return json.loads(json.dumps(DEFAULT_STYLE))


def style_hash(style: dict[str, Any] | None) -> str:
    return hashlib.sha256(json.dumps(safe(style), sort_keys=True).encode()).hexdigest()


def catalog() -> dict[str, Any]:
    return {"templates": TEMPLATES, "palettes": PALETTES,
            "fonts": [{k: f[k] for k in ("key", "label", "kind")} for f in FONTS],
            "sections": [{"key": s["key"], "label": s["label"]} for s in SECTIONS],
            "default_style": DEFAULT_STYLE, "min_contrast": MIN_CONTRAST}
