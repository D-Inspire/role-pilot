"use client";

import { useState } from "react";

import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { api, errorMessage } from "@/lib/api/client";

type Answer = { question: string; answer: string };

/** Everything needed to apply by hand: the tailored CV and cover letter as PDFs, plus one-tap copies of the
 * cover letter, CV text and each answer for pasting into an employer's form. Always the saved revision. */
export function ExportPanel({ appId, coverLetter, resume, answers, dirty }: {
  appId: string; coverLetter: string; resume: string; answers: Answer[]; dirty: boolean;
}) {
  const [busy, setBusy] = useState<string | null>(null);
  const [note, setNote] = useState<{ ok: boolean; text: string } | null>(null);

  const download = async (kind: "cv" | "cover_letter") => {
    setBusy(kind); setNote(null);
    try {
      const { url } = (await api.post<{ url: string }>(`/applications/${appId}/documents/${kind}/download-link`)).data;
      window.location.assign(url); // short-lived link; the browser saves the PDF
    } catch (e) { setNote({ ok: false, text: errorMessage(e) }); } finally { setBusy(null); }
  };
  const copy = async (label: string, text: string) => {
    try { await navigator.clipboard.writeText(text); setNote({ ok: true, text: `${label} copied.` }); }
    catch { setNote({ ok: false, text: "Couldn’t copy — select the text in Edit mode and copy it manually." }); }
  };
  const plain = (md: string) => md.replace(/^#{1,3}\s+/gm, "").replace(/\*\*/g, "");

  return (
    <Card title="Apply manually">
      <p className="text-sm text-text-muted">Download the tailored documents, then paste anything the employer’s form asks for.</p>
      <div className="mt-3 grid gap-2">
        <Button variant="secondary" loading={busy === "cv"} disabled={dirty} onClick={() => download("cv")}>Download CV (PDF)</Button>
        <Button variant="secondary" loading={busy === "cover_letter"} disabled={dirty} onClick={() => download("cover_letter")}>
          Download cover letter (PDF)</Button>
        <Button variant="quiet" onClick={() => copy("Cover letter", coverLetter)}>Copy cover letter</Button>
        <Button variant="quiet" onClick={() => copy("CV text", plain(resume))}>Copy CV text</Button>
      </div>
      {answers.some((a) => a.answer.trim()) && (
        <ul className="mt-3 space-y-1 text-sm">{answers.filter((a) => a.answer.trim()).map((a) => (
          <li key={a.question} className="flex items-center justify-between gap-2">
            <span className="truncate" title={a.question}>{a.question}</span>
            <Button size="sm" variant="quiet" aria-label={`Copy answer: ${a.question}`} onClick={() => copy("Answer", a.answer)}>Copy</Button>
          </li>))}</ul>)}
      {dirty && <p className="mt-2 text-xs text-warning-text">Save your edits first — downloads use the saved revision.</p>}
      {note && <p role="status" className={`mt-2 text-xs ${note.ok ? "text-success-text" : "text-danger-text"}`}>{note.text}</p>}
    </Card>
  );
}
