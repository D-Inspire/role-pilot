"use client";

import Link from "next/link";
import { useRef, useState } from "react";

import { Badge, RiskBadge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Notice } from "@/components/ui/Feedback";
import { Checkbox, Input, Textarea } from "@/components/ui/Field";
import { api, errorMessage, postIdempotent } from "@/lib/api/client";
import type { LinkFields, LinkImportResult, LinkPreview } from "@/lib/api/types";

const ELIGIBILITY: Record<string, string> = { explicit_worldwide: "Worldwide (stated)", explicit_regions: "Regions stated",
  restricted: "Restricted", unclear: "Eligibility unclear" };
const SOURCE_LABEL: Record<string, string> = { jsonld: "from the page's job data", greenhouse: "from Greenhouse",
  lever: "from Lever", page_meta: "from the page", page_heading: "from the page heading", page_main: "from the page",
  page_text: "from the page", ai_from_page: "picked out of the page by AI", first_line: "first line of your text",
  domain: "guessed from the web address", pasted_text: "your pasted text", missing: "not found" };
const EDITABLE: { key: keyof LinkFields; label: string }[] = [
  { key: "title", label: "Job title" }, { key: "employer", label: "Employer" },
  { key: "location_text", label: "Location / who can apply" }, { key: "employment_type", label: "Employment type" },
  { key: "compensation_text", label: "Pay" }];

type Flag = { code?: string; detail?: string };

/**
 * Apply from a pasted link (LINK-001…007): read the job, let the user check and correct it, then draft the
 * application. The backend never submits from here — the result is a package to review.
 */
export function LinkImport({ initialUrl = "", onImported }: { initialUrl?: string;
  onImported: (r: LinkImportResult) => void }) {
  const [url, setUrl] = useState(initialUrl);
  const [text, setText] = useState("");
  const [showText, setShowText] = useState(false);
  const [preview, setPreview] = useState<LinkPreview | null>(null);
  const [edits, setEdits] = useState<LinkFields>({});
  const [ackRisk, setAckRisk] = useState(false);
  const [busy, setBusy] = useState<"read" | "draft" | "add" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const importKey = useRef<string>(crypto.randomUUID());

  const read = async () => {
    setBusy("read"); setError(null); setPreview(null); setEdits({}); setAckRisk(false);
    importKey.current = crypto.randomUUID();
    try {
      // Reading can involve fetching the page and an AI pass, so allow longer than the default 30s.
      const r = (await api.post<LinkPreview>("/jobs/import-link/preview", { url: url.trim(), text: text.trim() || null },
        { timeout: 90_000 })).data;
      setPreview(r);
      if (r.status === "needs_text") setShowText(true);
    } catch (e) { setError(errorMessage(e)); } finally { setBusy(null); }
  };

  const submit = async (prepare: boolean) => {
    setBusy(prepare ? "draft" : "add"); setError(null);
    const overrides = Object.fromEntries(Object.entries(edits).filter(([, v]) => typeof v === "string" && v.trim()));
    try {
      const r = await postIdempotent<LinkImportResult>("/jobs/import-link", { url: url.trim(), text: text.trim() || null,
        overrides: Object.keys(overrides).length ? overrides : null, prepare, acknowledge_risk: ackRisk },
        `${importKey.current}-${prepare ? "draft" : "add"}`, 90_000);
      onImported(r);
    } catch (e) { setError(errorMessage(e)); } finally { setBusy(null); }
  };

  const ready = preview?.status === "ready" ? preview : null;
  const f = ready?.fields;
  const flags = (ready?.risk_flags ?? []) as Flag[];
  const highRisk = ready?.risk_level === "high";
  const existingApp = ready?.existing?.application_id;
  const required = ready?.requirements_required ?? [];
  const preferred = ready?.requirements_preferred ?? [];
  const sources = ready?.field_sources ?? {};

  return (
    <div className="space-y-4">
      <Card title="1. Paste the job link">
        <div className="space-y-3">
          <Input label="Job link" type="url" inputMode="url" placeholder="https://…" value={url}
            onChange={(e) => { setUrl(e.target.value); setPreview(null); }}
            hint="A job page from any careers site, Greenhouse, Lever, Workable… RolePilot only reads public pages." />
          {showText ? (
            <Textarea label="Job text" rows={8} value={text} onChange={(e) => setText(e.target.value)}
              hint="Copy the whole job description from your browser and paste it here." />
          ) : (
            <button type="button" className="text-sm text-primary underline" onClick={() => setShowText(true)}>
              Paste the job text instead</button>
          )}
          <Button onClick={read} loading={busy === "read"} disabled={!url.trim() || busy !== null}>Read job</Button>
          {busy === "read" && <p role="status" className="text-xs text-text-muted">Reading the job… this can take up to a minute.</p>}
        </div>
      </Card>

      {error && <Notice tone="danger">{error}</Notice>}
      {preview?.status === "needs_text" && (
        <Notice tone="warning" title="Paste the job text">{preview.message}</Notice>)}

      {ready && f && (
        <Card title="2. Check what RolePilot read" actions={<Badge tone="neutral">{SOURCE_LABEL[ready.extraction_method ?? ""]
          ?? ready.extraction_method}</Badge>}>
          <div className="space-y-4">
            {ready.message && <Notice tone="info">{ready.message}</Notice>}
            {ready.injection_suspected && (
              <Notice tone="warning" title="This page contains instructions aimed at AI tools">
                RolePilot treats them as text and ignores them. Check the job is genuine before applying.</Notice>)}
            {flags.length > 0 && (
              <Notice tone={highRisk ? "danger" : "warning"} title="Things to check about this listing">
                <ul className="list-disc pl-4">{flags.map((fl, i) => <li key={i}>{fl.detail ?? fl.code}</li>)}</ul>
              </Notice>)}
            <div className="grid gap-3 sm:grid-cols-2">
              {EDITABLE.map(({ key, label }) => {
                const original = (f as Record<string, unknown>)[key] as string | null | undefined;
                const src = sources[key];
                return (
                  <Input key={key} label={label} value={edits[key] ?? original ?? ""}
                    disabled={!!ready.existing}
                    onChange={(e) => setEdits({ ...edits, [key]: e.target.value })}
                    hint={edits[key] !== undefined && edits[key] !== original ? "Your correction"
                      : src ? SOURCE_LABEL[src] ?? src : original ? undefined : "Not stated — add it if you know it"} />
                );
              })}
            </div>
            <div className="flex flex-wrap items-center gap-2 text-sm">
              <RiskBadge level={ready.risk_level} />
              <Badge tone={ready.eligibility_status === "unclear" ? "warning" : "neutral"}>
                {ELIGIBILITY[ready.eligibility_status ?? ""] ?? ready.eligibility_status}</Badge>
              {ready.remote_status && <Badge tone="neutral">{ready.remote_status}</Badge>}
            </div>
            <div>
              <h3 className="text-sm font-semibold">Requirements RolePilot will tailor to</h3>
              {required.length + preferred.length === 0 ? (
                <p className="text-sm text-text-muted">No requirement list found; the full description is used.</p>
              ) : (
                <ul className="mt-1 list-disc pl-5 text-sm">
                  {required.map((r) => <li key={`r-${r}`}>{r}</li>)}
                  {preferred.map((r) => <li key={`p-${r}`} className="text-text-muted">{r} (preferred)</li>)}
                </ul>
              )}
            </div>
            <details className="text-sm">
              <summary className="cursor-pointer text-primary">Description ({f.description_chars.toLocaleString()} characters)</summary>
              <p className="mt-2 whitespace-pre-wrap text-text-muted">{f.description_excerpt}{f.description_chars > f.description_excerpt.length && "…"}</p>
            </details>
            {highRisk && (
              <Checkbox label="I've checked this employer independently and still want to draft an application"
                checked={ackRisk} onChange={(e) => setAckRisk(e.target.checked)} />)}
            <div className="flex flex-wrap gap-2">
              {existingApp ? (
                <Link href={`/applications/${existingApp}`}
                  className="inline-flex min-h-11 items-center rounded-md bg-primary px-4 text-sm font-medium text-on-primary">
                  Open my application</Link>
              ) : (<>
                <Button onClick={() => submit(true)} loading={busy === "draft"} disabled={busy !== null || (highRisk && !ackRisk)}>
                  Draft my application</Button>
                <Button variant="secondary" onClick={() => submit(false)} loading={busy === "add"} disabled={busy !== null}>
                  Just save the job</Button></>)}
            </div>
            <p className="text-xs text-text-muted">Drafting writes a CV and cover letter for this job from your verified
              details. Nothing is sent to the employer until you review and confirm it.</p>
          </div>
        </Card>
      )}
    </div>
  );
}
