"use client";

import { useEffect, useMemo, useState } from "react";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Notice, Skeleton } from "@/components/ui/Feedback";
import { Checkbox, Select } from "@/components/ui/Field";
import { api, errorDetails, errorMessage } from "@/lib/api/client";
import { useApi } from "@/lib/api/hooks";
import type { CvCatalog, CvStyle, CvStyleResponse } from "@/lib/api/types";

type ColorKey = "heading" | "accent" | "text" | "muted";
type Problem = { field: ColorKey; label: string; ratio: number; required: number; suggestion: string };
const COLOR_LABEL: Record<ColorKey, string> = { heading: "Headings", accent: "Accent", text: "Body text", muted: "Secondary text" };
const HEX = /^#[0-9A-Fa-f]{6}$/;

/** WCAG contrast on white — shown live as guidance only; the server enforces the rule when saving. */
export function contrastOnWhite(hex: string): number {
  if (!HEX.test(hex)) return 0;
  const ch = (i: number) => { const c = parseInt(hex.slice(i, i + 2), 16) / 255; return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; };
  const lum = 0.2126 * ch(1) + 0.7152 * ch(3) + 0.0722 * ch(5);
  return Math.round((1.05 / (lum + 0.05)) * 100) / 100;
}

/** A small, faithful sketch of the chosen layout (the exact result is the PDF preview). */
function Thumbnail({ style, sections }: { style: CvStyle; sections: { key: string; label: string }[] }) {
  const c = style.colors;
  const visible = style.section_order.filter((k) => !style.hidden_sections.includes(k));
  const label = (k: string) => sections.find((s) => s.key === k)?.label ?? k;
  const serif = style.font === "ptserif";
  const sidebar = style.template === "modern";
  const side = sidebar ? visible.filter((k) => ["skills", "languages", "certifications"].includes(k)) : [];
  const main = visible.filter((k) => !side.includes(k));
  const heading = (k: string) => (
    <p key={k} className={`mt-2 text-[9px] font-bold uppercase ${style.template === "classic" || sidebar ? "border-b border-border" : ""}`}
      style={{ color: style.template === "ats" ? c.heading : c.accent,
        letterSpacing: style.template === "minimal" ? "0.12em" : undefined }}>{label(k)}</p>
  );
  const lines = (n: number) => Array.from({ length: n }, (_, i) => (
    <span key={i} className="mt-1 block h-1 rounded" style={{ background: c.text, opacity: 0.22, width: `${92 - i * 14}%` }} />));
  return (
    <div aria-label="Layout sketch" role="img" className="flex aspect-[1/1.414] w-full max-w-60 overflow-hidden rounded border border-border bg-white shadow-soft"
      style={{ fontFamily: serif ? "Georgia, serif" : "system-ui, sans-serif" }}>
      {sidebar && (
        <div className="w-1/3 p-2" style={{ background: `${c.accent}1A` }}>
          <p className="text-[10px] font-bold leading-tight" style={{ color: c.heading }}>Your Name</p>
          <p className="text-[7px] font-bold" style={{ color: c.accent }}>Your title</p>
          {side.map((k) => <div key={k}>{heading(k)}{lines(2)}</div>)}
        </div>
      )}
      <div className="flex-1 p-3">
        {!sidebar && <>
          <p className="text-[13px] leading-tight" style={{ color: style.template === "ats" ? c.text : c.heading,
            fontWeight: style.template === "minimal" ? 400 : 700 }}>Your Name</p>
          <p className="text-[8px] font-bold" style={{ color: style.template === "ats" ? c.text : c.accent }}>Your title</p>
          <p className="text-[7px]" style={{ color: c.muted }}>email · phone · links</p>
        </>}
        {main.slice(0, 5).map((k) => <div key={k}>{heading(k)}{lines(3)}</div>)}
      </div>
    </div>
  );
}

/** Settings → CV design (PRD v1.2 Phases 5–6). Saved as the default for every CV you download or email. */
export function CvDesigner() {
  const { data: catalog } = useApi<CvCatalog>("/cv-styles/catalog");
  const { data: saved, mutate } = useApi<CvStyleResponse>("/me/cv-style");
  const [style, setStyle] = useState<CvStyle | null>(null);
  const [problems, setProblems] = useState<Problem[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [msg, setMsg] = useState<{ tone: "success" | "danger"; text: string } | null>(null);
  useEffect(() => { if (saved && !style) setStyle(saved.style); }, [saved, style]);
  const dirty = useMemo(() => !!style && !!saved && JSON.stringify(style) !== JSON.stringify(saved.style), [style, saved]);
  if (!catalog || !saved || !style) return <Skeleton lines={10} />;

  const set = (patch: Partial<CvStyle>) => { setStyle({ ...style, ...patch }); setProblems([]); setMsg(null); };
  const setColor = (key: ColorKey, value: string) => set({ palette: null, colors: { ...style.colors, [key]: value.toUpperCase() } });
  const move = (key: string, delta: number) => {
    const order = [...style.section_order];
    const i = order.indexOf(key);
    const j = i + delta;
    if (i < 0 || j < 0 || j >= order.length) return;
    [order[i], order[j]] = [order[j]!, order[i]!];
    set({ section_order: order });
  };
  const run = async (label: string, fn: () => Promise<void>) => {
    setBusy(label); setMsg(null);
    try { await fn(); } catch (e) {
      const details = errorDetails(e);
      setProblems((details?.problems as Problem[] | undefined) ?? []);
      setMsg({ tone: "danger", text: errorMessage(e) });
    } finally { setBusy(null); }
  };
  const sectionLabel = (k: string) => catalog.sections.find((s) => s.key === k)?.label ?? k;

  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_280px]">
      <div className="space-y-4">
        {msg && <Notice tone={msg.tone}>{msg.text}</Notice>}
        <Card title="Template">
          <div role="radiogroup" aria-label="Template" className="grid gap-2 sm:grid-cols-2">
            {catalog.templates.map((t) => (
              <label key={t.key} className={`flex cursor-pointer gap-3 rounded-md border p-3 text-sm ${style.template === t.key ? "border-primary bg-primary-soft" : "border-border"}`}>
                <input type="radio" name="template" value={t.key} checked={style.template === t.key} onChange={() => set({ template: t.key })} className="mt-1" />
                <span><span className="font-semibold">{t.label}</span> {t.ats_friendly ? <Badge tone="success">ATS-friendly</Badge> : <Badge tone="warning">Less ATS-friendly</Badge>}
                  <span className="mt-1 block text-xs text-text-muted">{t.description}</span></span>
              </label>))}
          </div>
        </Card>
        <Card title="Colours">
          <div role="radiogroup" aria-label="Colour palette" className="flex flex-wrap gap-2">
            {catalog.palettes.map((p) => (
              <label key={p.key} className={`flex cursor-pointer items-center gap-2 rounded-md border px-3 py-2 text-sm ${style.palette === p.key ? "border-primary bg-primary-soft" : "border-border"}`}>
                <input type="radio" name="palette" value={p.key} checked={style.palette === p.key}
                  onChange={() => set({ palette: p.key, colors: { ...p.colors } })} />
                <span aria-hidden="true" className="flex">{(["heading", "accent", "muted"] as const).map((k) =>
                  <span key={k} className="h-4 w-4 rounded-full border border-white" style={{ background: p.colors[k] }} />)}</span>
                {p.label}
              </label>))}
            <span className={`flex items-center rounded-md border px-3 py-2 text-sm ${style.palette === null ? "border-primary bg-primary-soft" : "border-border"}`}>Custom</span>
          </div>
          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            {(Object.keys(COLOR_LABEL) as ColorKey[]).map((k) => {
              const value = style.colors[k];
              const ratio = contrastOnWhite(value);
              const need = catalog.min_contrast[k] ?? 4.5;
              const problem = problems.find((p) => p.field === k);
              return (
                <div key={k} className="text-sm">
                  <label htmlFor={`color-${k}`} className="font-medium">{COLOR_LABEL[k]}</label>
                  <div className="mt-1 flex items-center gap-2">
                    <input aria-label={`${COLOR_LABEL[k]} colour picker`} type="color" value={HEX.test(value) ? value : catalog.default_style.colors[k]}
                      onChange={(e) => setColor(k, e.target.value)} className="h-9 w-11 cursor-pointer rounded border border-border" />
                    <input id={`color-${k}`} value={value} maxLength={7} onChange={(e) => setColor(k, e.target.value)}
                      className="w-24 rounded-md border border-border-strong bg-surface px-2 py-1 font-mono text-sm" />
                    <Badge tone={ratio >= need ? "success" : "danger"}>{ratio.toFixed(1)}:1 {ratio >= need ? "readable" : `needs ${need}:1`}</Badge>
                  </div>
                  {problem && <Button size="sm" variant="quiet" className="mt-1" onClick={() => setColor(k, problem.suggestion)}>
                    Use {problem.suggestion} instead</Button>}
                </div>);
            })}
          </div>
        </Card>
        <Card title="Font">
          <Select label="Font" value={style.font} onChange={(e) => set({ font: e.target.value })}
            options={catalog.fonts.map((f) => ({ value: f.key, label: `${f.label} (${f.kind === "serif" ? "serif" : "sans-serif"})` }))} />
          <p className="mt-2 text-xs text-text-muted">Names with accents or Yoruba letters (Ọ, Ṣ, ẹ) always print correctly.</p>
        </Card>
        <Card title="Sections">
          <p className="text-xs text-text-muted">Reorder or hide sections. Hiding only changes how the CV looks — nothing is deleted.</p>
          <ol className="mt-2 divide-y divide-border">
            {style.section_order.map((k, i) => (
              <li key={k} className="flex flex-wrap items-center justify-between gap-2 py-2">
                <Checkbox label={sectionLabel(k)} checked={!style.hidden_sections.includes(k)} onChange={(e) => set({
                  hidden_sections: e.target.checked ? style.hidden_sections.filter((h) => h !== k) : [...style.hidden_sections, k] })} />
                <span className="flex gap-1">
                  <Button size="sm" variant="quiet" aria-label={`Move ${sectionLabel(k)} up`} disabled={i === 0} onClick={() => move(k, -1)}>↑</Button>
                  <Button size="sm" variant="quiet" aria-label={`Move ${sectionLabel(k)} down`} disabled={i === style.section_order.length - 1} onClick={() => move(k, 1)}>↓</Button>
                </span>
              </li>))}
          </ol>
        </Card>
      </div>
      <div className="space-y-3 lg:sticky lg:top-4 lg:self-start">
        <Thumbnail style={style} sections={catalog.sections} />
        <Button className="w-full" variant="secondary" loading={busy === "preview"} onClick={() => run("preview", async () => {
          const r = (await api.post<{ url: string }>("/cv-styles/preview-link", { style })).data;
          window.open(r.url, "_blank", "noopener");
        })}>Preview PDF</Button>
        <Button className="w-full" disabled={!dirty} loading={busy === "save"} onClick={() => run("save", async () => {
          const r = (await api.put<CvStyleResponse>("/me/cv-style", style)).data;
          await mutate(r, { revalidate: false }); setStyle(r.style);
          setMsg({ tone: "success", text: "Saved. Every CV you download or email now uses this design." });
        })}>Save as my CV design</Button>
        {!saved.is_default && <Button className="w-full" variant="quiet" loading={busy === "reset"} onClick={() => run("reset", async () => {
          const r = (await api.delete<CvStyleResponse>("/me/cv-style")).data;
          await mutate(r, { revalidate: false }); setStyle(r.style);
          setMsg({ tone: "success", text: "Back to the standard design." });
        })}>Reset to standard</Button>}
        <p className="text-xs text-text-muted">Applies to your CV only — cover letters keep their simple layout. Applications you already
          confirmed keep the design they were confirmed with.</p>
      </div>
    </div>
  );
}
