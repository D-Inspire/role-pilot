"""CV designer (PRD v1.2 Phases 5–6): templates, palettes, custom colours with contrast checks, fonts, sections."""

from __future__ import annotations

import io
import logging
import uuid
from urllib.parse import parse_qs, urlparse

import pytest
from pypdf import PdfReader
from sqlalchemy import select

from app.applications import cv_document, cv_styles, documents
from app.applications.cv_style_store import style_for_package
from app.core.errors import ValidationFailed
from app.models.applications import ApplicationConfirmation, ApplicationPackage
from tests.test_applications_commands import complete_package
from tests.test_jobs import setup_jobs
from tests.test_link_import import DESCRIPTION, POSTING, html, jsonld_page

CV = """# Ọlá Ṣèyí Adébáyọ̀
**Senior Software Engineer**
ola@example.com · +234 800 000 0000

## Professional Summary
Builds reliable APIs.

## Core Skills
**Aligned with this role:** Python · FastAPI

## Professional Experience
### **Senior Engineer** · Example Ltd · 2021 – present
- Owns the core API.

## Education
- BSc Computer Science, University of Lagos

## Languages
English, Yorùbá
"""


def text_of(pdf: bytes) -> str:
    return "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(pdf)).pages)


def style(**over):
    return cv_styles.validate({**cv_styles.DEFAULT_STYLE, **over})


# ---------------------------------------------------------------- catalogue & validation ----------------
def test_every_preset_palette_passes_contrast():
    for p in cv_styles.PALETTES:
        s = cv_styles.validate({"palette": p["key"]})
        for key, value in s["colors"].items():
            assert cv_styles.contrast_on_white(value) >= cv_styles.MIN_CONTRAST[key], (p["key"], key)


def test_low_contrast_is_rejected_with_a_passing_suggestion():
    with pytest.raises(ValidationFailed) as exc:
        cv_styles.validate({"palette": None, "colors": {"heading": "#1F2937", "accent": "#9AD0B5", "text": "#BBBBBB",
                                                         "muted": "#5A6370"}})
    problems = {p["field"]: p for p in exc.value.details["problems"]}
    assert set(problems) == {"accent", "text"}
    for field, p in problems.items():
        assert cv_styles.contrast_on_white(p["suggestion"]) >= cv_styles.MIN_CONTRAST[field]


@pytest.mark.parametrize("bad", [{"template": "fancy"}, {"font": "comic-sans"}, {"palette": "neon"},
                                 {"colors": {"heading": "red", "accent": "#13805B", "text": "#1F2937", "muted": "#5A6370"}},
                                 {"section_order": ["summary", "<script>"]},
                                 {"hidden_sections": [s["key"] for s in cv_styles.SECTIONS]}])
def test_invalid_styles_are_rejected(bad):
    with pytest.raises(ValidationFailed):
        cv_styles.validate({**cv_styles.DEFAULT_STYLE, **bad})


def test_editing_a_palette_colour_makes_it_custom_and_order_is_completed():
    s = cv_styles.validate({"palette": "navy", "colors": {**cv_styles.PALETTE_BY_KEY["navy"]["colors"], "accent": "#0B3D91"},
                            "section_order": ["experience", "summary"]})
    assert s["palette"] is None and s["colors"]["accent"] == "#0B3D91"
    assert s["section_order"][:2] == ["experience", "summary"] and len(s["section_order"]) == len(cv_styles.SECTIONS)


# ---------------------------------------------------------------- rendering -----------------------------
@pytest.mark.parametrize("template", [t["key"] for t in cv_styles.TEMPLATES])
@pytest.mark.parametrize("font", [f["key"] for f in cv_styles.FONTS])
def test_every_template_and_font_renders(template, font, caplog):
    caplog.set_level(logging.WARNING)
    pdf = documents.render_cv(CV, name="Ọlá", style=style(template=template, font=font))
    assert pdf.startswith(b"%PDF")
    text = text_of(pdf)
    assert "Senior Engineer" in text and "Builds reliable APIs" in text
    assert "missing the following glyphs" not in caplog.text  # Yoruba letters fall back to Lato, never dropped


def test_ats_safe_extracts_cleanly_in_order():
    text = text_of(documents.render_cv(CV, name="", style=style(template="ats")))
    order = [text.find(h) for h in ("Professional Summary", "Core Skills", "Professional Experience", "Education")]
    assert all(i >= 0 for i in order) and order == sorted(order)
    assert "ola@example.com" in text


def test_hidden_and_reordered_sections_change_rendering_only():
    s = style(section_order=["education", "experience", "summary"], hidden_sections=["languages", "skills"])
    text = text_of(documents.render_cv(CV, name="", style=s))
    assert "Yorùbá" not in text and "FastAPI" not in text  # hidden
    up = text.upper()
    assert -1 < up.find("EDUCATION") < up.find("PROFESSIONAL EXPERIENCE") < up.find("PROFESSIONAL SUMMARY")
    doc = cv_document.parse(CV)
    assert [x.key for x in doc.sections] == ["summary", "skills", "experience", "education", "languages"]  # untouched


def test_modern_puts_skills_and_languages_in_the_sidebar():
    doc = cv_document.parse(CV)
    assert doc.name.startswith("Ọlá") and doc.title == "Senior Software Engineer" and doc.contact
    text = text_of(documents.render_cv(CV, name="", style=style(template="modern")))
    assert "SKILLS" in text.upper() and "CONTACT" in text.upper()


def test_unknown_sections_are_kept_after_known_ones():
    doc = cv_document.parse(CV + "\n## Volunteering\nMentor at a coding club\n")
    arranged = cv_document.arrange(doc, style())
    assert arranged[-1].key.startswith("custom:") and arranged[-1].title == "Volunteering"


# ---------------------------------------------------------------- API -----------------------------------
def test_style_api_round_trip_and_contrast_error(client, auth):
    cat = client.get("/api/v1/cv-styles/catalog", headers=auth).json()
    assert {t["key"] for t in cat["templates"]} == {"classic", "modern", "minimal", "ats"}
    assert next(t for t in cat["templates"] if t["key"] == "modern")["ats_friendly"] is False
    assert len(cat["palettes"]) == 6 and {f["key"] for f in cat["fonts"]} >= {"poppins", "lato", "ptserif"}
    got = client.get("/api/v1/me/cv-style", headers=auth).json()
    assert got["is_default"] is True and got["style"]["template"] == "classic"
    saved = client.put("/api/v1/me/cv-style", headers=auth, json={**got["style"], "template": "modern",
                                                                    "palette": "teal", "colors": None, "font": "lato"})
    assert saved.status_code == 200, saved.text
    assert saved.json()["style"]["colors"]["accent"] == "#0F766E" and saved.json()["is_default"] is False
    bad = client.put("/api/v1/me/cv-style", headers=auth, json={**got["style"], "palette": None,
                                                                 "colors": {**got["style"]["colors"], "text": "#DDDDDD"}})
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "low_contrast"
    assert bad.json()["error"]["details"]["problems"][0]["suggestion"].startswith("#")
    assert client.delete("/api/v1/me/cv-style", headers=auth).json()["is_default"] is True


def test_preview_link_renders_unsaved_style_and_is_signed(client, auth):
    from tests.conftest import register_and_login

    r = client.post("/api/v1/cv-styles/preview-link", headers=auth,
                    json={"style": {**cv_styles.DEFAULT_STYLE, "template": "minimal", "font": "ptserif"}})
    url = r.json()["url"]
    pdf = client.get(url)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    assert "Professional Summary".upper() in text_of(pdf.content).upper()  # the sample CV
    token = parse_qs(urlparse(url).query)["token"][0]
    assert client.get(f"/api/v1/cv-styles/preview?token={token[:-4]}AAAA").status_code == 404
    other = register_and_login(client, "member@example.com")
    assert client.post("/api/v1/cv-styles/preview-link", headers=other,
                       json={"application_id": str(uuid.uuid4())}).status_code == 404


def test_confirmed_package_keeps_its_style(client, auth, serve, db):
    setup_jobs(client, auth)
    serve({"https://careers.acmepay.example/jobs/77": html(jsonld_page(dict(POSTING, description=DESCRIPTION)))})
    app_id = client.post("/api/v1/jobs/import-link", headers=auth,
                         json={"url": "https://careers.acmepay.example/jobs/77"}).json()["application_id"]
    complete_package(client, auth, app_id)
    client.put("/api/v1/me/cv-style", headers=auth, json={**cv_styles.DEFAULT_STYLE, "template": "modern"})
    s = client.post(f"/api/v1/applications/{app_id}/request-confirmation", headers=auth).json()
    conf = db.get(ApplicationConfirmation, uuid.UUID(s["confirmation_id"]))
    assert conf.cv_style_snapshot["template"] == "modern"
    client.post(f"/api/v1/applications/{app_id}/confirm-submit", headers=auth, json={
        "confirmation_id": s["confirmation_id"], "challenge": s["challenge"], "job_id": s["job_id"],
        "package_hash": s["package_hash"], "destination_domain": s["destination_domain"],
        "attachments_hash": s["attachments_hash"], "acknowledge_warnings": True})
    client.put("/api/v1/me/cv-style", headers=auth, json={**cv_styles.DEFAULT_STYLE, "template": "ats"})
    pkg = db.scalar(select(ApplicationPackage).where(ApplicationPackage.id == conf.package_id))
    assert style_for_package(db, pkg)["template"] == "modern"  # not silently changed by the new default


def test_style_change_after_review_blocks_the_email(client, auth, serve, monkeypatch):
    from app.core.config import get_settings
    from app.mail import smtp
    from tests.test_email_submission import (
        RecordingSMTP,
        choose_recipient,
        confirm,
        connect_smtp,
        prepared_app,
    )

    RecordingSMTP.outbox, RecordingSMTP.fail_send = [], None
    monkeypatch.setattr(smtp, "smtp_factory", RecordingSMTP)
    monkeypatch.setattr(smtp, "resolve_hosts", False)
    monkeypatch.setattr(get_settings(), "email_submission_enabled", True)
    app_id = prepared_app(client, auth, serve)
    connect_smtp(client, auth)
    choose_recipient(client, auth, app_id)
    s = client.post(f"/api/v1/applications/{app_id}/request-confirmation", headers=auth).json()
    client.put("/api/v1/me/cv-style", headers=auth, json={**cv_styles.DEFAULT_STYLE, "template": "minimal"})
    r = client.post(f"/api/v1/applications/{app_id}/confirm-submit", headers=auth, json={
        "confirmation_id": s["confirmation_id"], "challenge": s["challenge"], "job_id": s["job_id"],
        "package_hash": s["package_hash"], "destination_domain": s["destination_domain"],
        "attachments_hash": s["attachments_hash"], "acknowledge_warnings": False})
    assert r.json()["error"]["code"] == "email_changed" and RecordingSMTP.outbox == []
    _, ok = confirm(client, auth, app_id)  # reviewed again with the new design → sends, with that design
    assert ok.status_code == 200 and len(RecordingSMTP.outbox) == 1
