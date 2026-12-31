"""PDF exports of a reviewed application package: the tailored CV and the cover letter, ready to upload or
attach when submitting manually or by email.

The CV is laid out by the user's CV style (PRD v1.2 CVD): template, colours, font and section order. It renders the
small Markdown subset the package builder emits (``#``/``##``/``###`` headings, ``- `` bullets, ``**bold**``); text
is laid out as data only — nothing in it is interpreted as markup beyond that subset.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from fpdf import FPDF
from fpdf.enums import WrapMode
from sqlalchemy.orm import Session

from app.applications.cv_document import CvDocument, Section, arrange, parse
from app.applications.cv_styles import DEFAULT_STYLE, FONT_BY_KEY, rgb, safe, tint

FONT_DIR = Path(__file__).parent / "fonts"
RULE = (205, 211, 218)
BULLET = re.compile(r"^\s*[-•*]\s+")
BOLD = re.compile(r"(\*\*[^*]+\*\*)")
Color = tuple[int, int, int]
SIDEBAR_SECTIONS = ("skills", "languages", "certifications")


class _Doc(FPDF):
    def __init__(self, title: str, author: str, *, font: str = "poppins", colors: dict[str, str] | None = None) -> None:
        super().__init__(format="A4")
        f = FONT_BY_KEY.get(font, FONT_BY_KEY["poppins"])
        self.add_font("Body", "", str(FONT_DIR / f["regular"]))
        self.add_font("Body", "B", str(FONT_DIR / f["bold"]))
        # Lato covers characters some fonts lack (e.g. Yoruba Ọ, Ṣ, ẹ), so every name renders correctly.
        self.add_font("Fallback", "", str(FONT_DIR / "Lato-Regular.ttf"))
        self.add_font("Fallback", "B", str(FONT_DIR / "Lato-Bold.ttf"))
        self.set_fallback_fonts(["Fallback"], exact_match=False)
        c = colors or DEFAULT_STYLE["colors"]
        self.ink, self.muted = rgb(c["text"]), rgb(c["muted"])
        self.accent, self.heading = rgb(c["accent"]), rgb(c["heading"])
        self.sidebar: tuple[float, Color] | None = None
        self.set_margins(18, 16, 18)
        self.set_auto_page_break(True, margin=16)
        self.set_title(title)
        self.set_author(author)
        self.set_creator("RolePilot")

    def header(self) -> None:
        if self.sidebar:  # Modern: a light tint behind the sidebar on every page (text stays dark on it)
            width, fill = self.sidebar
            self.set_fill_color(*fill)
            self.rect(0, 0, width, self.h, style="F")

    def footer(self) -> None:
        if self.page_no() > 1:
            self.set_y(-12)
            self.font(7.5, color=self.muted)
            self.cell(0, 6, f"Page {self.page_no()}", align="R")

    def font(self, size: float, bold: bool = False, color: Color | None = None) -> None:
        self.set_font("Body", "B" if bold else "", size)
        self.set_text_color(*(color or self.ink))

    def rich(self, text: str, size: float, height: float, indent: float = 0, color: Color | None = None) -> None:
        """A wrapped paragraph where ``**…**`` runs are bold."""
        left = self.l_margin
        self.set_left_margin(left + indent)
        self.set_x(left + indent)
        for part in BOLD.split(text):
            if not part:
                continue
            bold = part.startswith("**") and part.endswith("**") and len(part) > 4
            self.font(size, bold, color)
            self.write(height, part[2:-2] if bold else part)
        self.ln(height)
        self.set_left_margin(left)

    def bullet(self, text: str, size: float, height: float, mark: str = "•") -> None:
        y = self.get_y()
        if y + height > self.page_break_trigger and self.auto_page_break:
            self.add_page()
            y = self.get_y()
        self.font(size, color=self.accent if mark == "•" else self.ink)
        self.set_xy(self.l_margin + 1.5, y)
        self.cell(4, height, mark)
        self.set_y(y)
        self.rich(text, size, height, indent=6)

    def rule(self, color: Color = RULE, width: float = 0.3) -> None:
        self.set_draw_color(*color)
        self.set_line_width(width)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())


def _bytes(pdf: FPDF) -> bytes:
    return bytes(pdf.output())


def _body(pdf: _Doc, s: Section, size: float = 9.5, height: float = 5, mark: str = "•") -> None:
    for line in s.lines:
        if not line.strip():
            pdf.ln(1.2)
        elif line.startswith("### "):
            pdf.ln(1.5)
            role = line[4:].strip()
            pdf.rich(role if "**" in role else f"**{role}**", size + 1, height + 0.6)
        elif BULLET.match(line):
            pdf.bullet(BULLET.sub("", line), size, height, mark)
        else:
            pdf.rich(line, size, height)


def _single_column(pdf: _Doc, doc: CvDocument, sections: list[Section], variant: str) -> None:
    """Classic, Minimal and ATS-safe share one column; they differ in weight, colour and rules."""
    pdf.add_page()
    ats, minimal = variant == "ats", variant == "minimal"
    if doc.name:
        pdf.font(18 if ats else 24 if minimal else 22, bold=not minimal, color=pdf.ink if ats else pdf.heading)
        pdf.multi_cell(0, 10, doc.name, new_x="LMARGIN", new_y="NEXT")
    if doc.title:
        pdf.font(11 if ats else 11.5, bold=True, color=pdf.ink if ats else pdf.accent)
        pdf.multi_cell(0, 6, doc.title, new_x="LMARGIN", new_y="NEXT")
    for line in doc.contact:
        pdf.font(9, color=pdf.ink if ats else pdf.muted)
        pdf.multi_cell(0, 5, line.replace("**", ""), new_x="LMARGIN", new_y="NEXT", wrapmode=WrapMode.CHAR)
    if minimal:
        pdf.ln(3)
        pdf.rule(pdf.accent, 0.4)
    pdf.ln(2)
    for s in sections:
        if ats:
            pdf.ln(4)
            pdf.font(11, bold=True, color=pdf.heading)
            pdf.cell(0, 6, s.title, new_x="LMARGIN", new_y="NEXT")
            pdf.ln(1)
            _body(pdf, s, mark="-")
        elif minimal:
            pdf.ln(5)
            pdf.font(9.5, bold=True, color=pdf.accent)
            pdf.set_char_spacing(1.2)
            pdf.cell(0, 6, s.title.upper(), new_x="LMARGIN", new_y="NEXT")
            pdf.set_char_spacing(0)
            pdf.ln(1.5)
            _body(pdf, s, height=5.4)
        else:
            pdf.ln(3)
            pdf.font(10.5, bold=True, color=pdf.accent)
            pdf.cell(0, 6, s.title.upper(), new_x="LMARGIN", new_y="NEXT")
            pdf.rule()
            pdf.ln(2)
            _body(pdf, s)


def _modern(pdf: _Doc, doc: CvDocument, sections: list[Section]) -> None:
    """A tinted sidebar (name, contact, skills, languages, certifications) beside the main column."""
    width, gap = 64.0, 9.0
    pdf.sidebar = (width, tint("#{:02X}{:02X}{:02X}".format(*pdf.accent), 0.10))
    pdf.set_margins(width + gap, 16, 16)
    pdf.add_page()
    main_left, main_right = pdf.l_margin, pdf.r_margin
    # Sidebar — fixed to the first page; it stops before the bottom edge instead of breaking across pages.
    pdf.set_auto_page_break(False)
    pdf.set_left_margin(10)
    pdf.set_right_margin(pdf.w - width + 6)
    pdf.set_xy(10, 18)
    limit = pdf.h - 18
    if doc.name:
        pdf.font(17, bold=True, color=pdf.heading)
        pdf.multi_cell(0, 8, doc.name, new_x="LMARGIN", new_y="NEXT")
    if doc.title:
        pdf.font(10, bold=True, color=pdf.accent)
        pdf.multi_cell(0, 5.5, doc.title, new_x="LMARGIN", new_y="NEXT")
    if doc.contact:
        pdf.ln(4)
        pdf.font(8.5, bold=True, color=pdf.accent)
        pdf.cell(0, 5, "CONTACT", new_x="LMARGIN", new_y="NEXT")
        for line in doc.contact:
            for part in [p.strip() for p in line.replace("**", "").split("·") if p.strip()]:
                pdf.font(8.5, color=pdf.ink)
                pdf.multi_cell(0, 4.6, part, new_x="LMARGIN", new_y="NEXT", wrapmode=WrapMode.CHAR)
    for s in [s for s in sections if s.key in SIDEBAR_SECTIONS]:
        if pdf.get_y() > limit - 20:
            break
        pdf.ln(4)
        pdf.font(8.5, bold=True, color=pdf.accent)
        pdf.cell(0, 5, s.title.upper(), new_x="LMARGIN", new_y="NEXT")
        for line in s.lines:
            if pdf.get_y() > limit:
                break
            text = BULLET.sub("", line).replace(" · ", ", ")
            if text.strip():
                pdf.rich(text, 8.5, 4.6)
    # Main column
    pdf.set_auto_page_break(True, margin=16)
    pdf.set_left_margin(main_left)
    pdf.set_right_margin(main_right)
    pdf.set_xy(main_left, 18)
    for i, s in enumerate(s for s in sections if s.key not in SIDEBAR_SECTIONS):
        if i:
            pdf.ln(4)
        pdf.font(10.5, bold=True, color=pdf.accent)
        pdf.cell(0, 6, s.title.upper(), new_x="LMARGIN", new_y="NEXT")
        pdf.rule()
        pdf.ln(2)
        _body(pdf, s)


def render_cv(markdown: str, *, name: str, style: dict[str, Any] | None = None) -> bytes:
    st = safe(style)
    doc = parse(markdown, name)
    sections = arrange(doc, st)
    pdf = _Doc(f"{doc.name} — CV" if doc.name else "CV", doc.name, font=st["font"], colors=st["colors"])
    if st["template"] == "modern":
        _modern(pdf, doc, sections)
    else:
        _single_column(pdf, doc, sections, st["template"])
    return _bytes(pdf)


def render_letter(text: str, *, name: str) -> bytes:
    pdf = _Doc(f"{name} — Cover letter" if name else "Cover letter", name)
    pdf.add_page()
    paragraphs = [p.strip("\n") for p in re.split(r"\n\s*\n", text.strip())]
    for i, para in enumerate(paragraphs):
        rows = para.splitlines()
        if i == 0 and name and rows and rows[0].strip() == name:
            pdf.font(18, bold=True)  # letterhead: name, then contact line
            pdf.cell(0, 9, name, new_x="LMARGIN", new_y="NEXT")
            pdf.font(9, color=pdf.muted)
            for row in rows[1:]:
                pdf.multi_cell(0, 5, row, new_x="LMARGIN", new_y="NEXT")
            pdf.ln(2)
            pdf.rule(pdf.accent, 0.6)
            pdf.ln(6)
            continue
        for row in rows:
            if BULLET.match(row):
                pdf.bullet(BULLET.sub("", row), 10.5, 6)
            else:
                pdf.rich(row, 10.5, 6)
        pdf.ln(3.5)
    return _bytes(pdf)


def filename(kind: str, name: str, employer: str) -> str:
    label = "CV" if kind == "cv" else "Cover-Letter"
    parts = [re.sub(r"[^A-Za-z0-9]+", "-", p).strip("-") for p in (name, label, employer) if p]
    return "-".join(p for p in parts if p)[:120] + ".pdf"


# ---------------------------------------------------------------- download links ------------------
KINDS = ("cv", "cover_letter")
LINK_PURPOSE = "package_document"
LINK_TTL_SECONDS = 300


def download_token(package_id: str, user_id: str, kind: str) -> str:
    from app.core.security import create_signed_token

    return create_signed_token(LINK_PURPOSE, package_id, LINK_TTL_SECONDS, {"uid": user_id, "kind": kind})


def resolve(db: Session, token: str) -> tuple[str, bytes]:
    """The PDF a download link points at — always the exact package revision it was issued for."""
    import uuid

    import jwt

    from app.core.errors import NotFoundError
    from app.core.security import decode_token
    from app.models.applications import ApplicationPackage
    from app.models.jobs import JobListing
    from app.models.user import User

    try:
        payload = decode_token(token, LINK_PURPOSE)
        pkg = db.get(ApplicationPackage, uuid.UUID(str(payload["sub"])))
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise NotFoundError("Download link expired or invalid") from exc
    if pkg is None or str(pkg.user_id) != payload.get("uid") or payload.get("kind") not in KINDS:
        raise NotFoundError("Document not found")
    from app.applications.package_builder import load_facts

    user = db.get(User, pkg.user_id)
    listing = db.get(JobListing, pkg.job_listing_id)
    name = (load_facts(db, user).get("full_name") if user else None) or (user.display_name if user else "")
    kind = str(payload["kind"])
    from app.applications.cv_style_store import style_for_package

    data = render_cv(pkg.resume_text, name=name, style=style_for_package(db, pkg)) if kind == "cv"         else render_letter(pkg.cover_letter_text, name=name)
    return filename(kind, name, listing.employer_name if listing else ""), data
