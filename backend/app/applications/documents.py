"""PDF exports of a reviewed application package: the tailored CV and the cover letter, ready to upload or
attach when submitting manually.

Renders the small Markdown subset the package builder emits (``#``/``##``/``###`` headings, ``- `` bullets,
``**bold**``). Text is laid out as data only — nothing in it is interpreted as markup beyond that subset.
"""

from __future__ import annotations

import re
from pathlib import Path

from fpdf import FPDF
from sqlalchemy.orm import Session

FONT_DIR = Path(__file__).parent / "fonts"
INK = (31, 41, 55)
MUTED = (90, 99, 112)
ACCENT = (19, 128, 91)  # brand emerald
RULE = (205, 211, 218)
BULLET = re.compile(r"^\s*[-•*]\s+")
BOLD = re.compile(r"(\*\*[^*]+\*\*)")


class _Doc(FPDF):
    def __init__(self, title: str, author: str) -> None:
        super().__init__(format="A4")
        self.add_font("Poppins", "", str(FONT_DIR / "Poppins-Regular.ttf"))
        self.add_font("Poppins", "B", str(FONT_DIR / "Poppins-SemiBold.ttf"))
        self.set_margins(18, 16, 18)
        self.set_auto_page_break(True, margin=16)
        self.set_title(title)
        self.set_author(author)
        self.set_creator("RolePilot")
        self.add_page()

    def footer(self) -> None:
        if self.page_no() > 1:
            self.set_y(-12)
            self.font(7.5, color=MUTED)
            self.cell(0, 6, f"Page {self.page_no()}", align="R")

    def font(self, size: float, bold: bool = False, color: tuple[int, int, int] = INK) -> None:
        self.set_font("Poppins", "B" if bold else "", size)
        self.set_text_color(*color)

    def rich(self, text: str, size: float, height: float, indent: float = 0, color: tuple[int, int, int] = INK) -> None:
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

    def bullet(self, text: str, size: float, height: float) -> None:
        y = self.get_y()
        if y + height > self.page_break_trigger:
            self.add_page()
            y = self.get_y()
        self.font(size, color=ACCENT)
        self.set_xy(self.l_margin + 1.5, y)
        self.cell(4, height, "•")
        self.set_y(y)
        self.rich(text, size, height, indent=6)


def _bytes(pdf: FPDF) -> bytes:
    return bytes(pdf.output())


def render_cv(markdown: str, *, name: str) -> bytes:
    pdf = _Doc(f"{name} — CV" if name else "CV", name)
    lines = [ln.rstrip() for ln in markdown.splitlines()]
    header = True  # lines before the first "##" are the name, title and contact block
    for line in lines:
        if not line.strip():
            if not header:
                pdf.ln(1.2)
            continue
        if line.startswith("## "):
            if header:
                header = False
                pdf.ln(2)
            pdf.ln(3)
            pdf.font(10.5, bold=True, color=ACCENT)
            pdf.cell(0, 6, line[3:].strip().upper(), new_x="LMARGIN", new_y="NEXT")
            pdf.set_draw_color(*RULE)
            pdf.set_line_width(0.3)
            pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
            pdf.ln(2)
        elif line.startswith("# "):
            pdf.font(22, bold=True)
            pdf.multi_cell(0, 10, line[2:].strip(), new_x="LMARGIN", new_y="NEXT")
        elif header and line.startswith("**") and line.endswith("**"):
            pdf.font(11.5, bold=True, color=ACCENT)
            pdf.multi_cell(0, 6, line.strip("*"), new_x="LMARGIN", new_y="NEXT")
        elif header:
            pdf.font(9, color=MUTED)
            pdf.multi_cell(0, 5, line, new_x="LMARGIN", new_y="NEXT")
        elif line.startswith("### "):
            pdf.ln(1.5)
            role = line[4:].strip()
            pdf.rich(role if "**" in role else f"**{role}**", 10.5, 5.6)
        elif BULLET.match(line):
            pdf.bullet(BULLET.sub("", line), 9.5, 5)
        else:
            pdf.rich(line, 9.5, 5)
    return _bytes(pdf)


def render_letter(text: str, *, name: str) -> bytes:
    pdf = _Doc(f"{name} — Cover letter" if name else "Cover letter", name)
    paragraphs = [p.strip("\n") for p in re.split(r"\n\s*\n", text.strip())]
    for i, para in enumerate(paragraphs):
        rows = para.splitlines()
        if i == 0 and name and rows and rows[0].strip() == name:
            pdf.font(18, bold=True)  # letterhead: name, then contact line
            pdf.cell(0, 9, name, new_x="LMARGIN", new_y="NEXT")
            pdf.font(9, color=MUTED)
            for row in rows[1:]:
                pdf.multi_cell(0, 5, row, new_x="LMARGIN", new_y="NEXT")
            pdf.set_draw_color(*ACCENT)
            pdf.set_line_width(0.6)
            pdf.line(pdf.l_margin, pdf.get_y() + 2, pdf.w - pdf.r_margin, pdf.get_y() + 2)
            pdf.ln(8)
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
    data = render_cv(pkg.resume_text, name=name) if kind == "cv" else render_letter(pkg.cover_letter_text, name=name)
    return filename(kind, name, listing.employer_name if listing else ""), data
