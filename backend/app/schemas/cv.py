from __future__ import annotations

import uuid

from pydantic import BaseModel, Field


class CvColors(BaseModel):
    heading: str = Field(max_length=7)
    accent: str = Field(max_length=7)
    text: str = Field(max_length=7)
    muted: str = Field(max_length=7)


class CvStyleIn(BaseModel):
    """Validated server-side against the catalogue and the contrast rules (WCAG AA on white)."""

    template: str = Field(max_length=20)
    palette: str | None = Field(default=None, max_length=20)  # null = custom colours
    colors: CvColors | None = None
    font: str = Field(max_length=20)
    section_order: list[str] = Field(default_factory=list, max_length=20)
    hidden_sections: list[str] = Field(default_factory=list, max_length=20)


class CvStyle(BaseModel):
    template: str
    palette: str | None
    colors: CvColors
    font: str
    section_order: list[str]
    hidden_sections: list[str]


class CvStyleOut(BaseModel):
    style: CvStyle
    is_default: bool  # True until the user saves their own


class CvPreviewIn(BaseModel):
    style: CvStyleIn | None = None  # unsaved edits; omitted = the saved default
    application_id: uuid.UUID | None = None  # preview with this application's CV instead of the latest/sample


class CvTemplateOut(BaseModel):
    key: str
    label: str
    description: str
    ats_friendly: bool


class CvPaletteOut(BaseModel):
    key: str
    label: str
    colors: CvColors


class CvFontOut(BaseModel):
    key: str
    label: str
    kind: str  # sans | serif


class CvSectionOut(BaseModel):
    key: str
    label: str


class CvCatalogOut(BaseModel):
    templates: list[CvTemplateOut]
    palettes: list[CvPaletteOut]
    fonts: list[CvFontOut]
    sections: list[CvSectionOut]
    default_style: CvStyle
    min_contrast: dict[str, float]
