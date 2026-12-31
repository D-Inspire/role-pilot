"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { useSWRConfig } from "swr";

import { ConfirmationPanel } from "@/components/applications/ConfirmationPanel";
import { DocumentPreview } from "@/components/applications/DocumentPreview";
import { EmailCard } from "@/components/applications/EmailCard";
import { ExportPanel } from "@/components/applications/ExportPanel";
import { RecipientCard } from "@/components/applications/RecipientCard";
import { Badge, StatusBadge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, PageHeader } from "@/components/ui/Card";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { Notice, Skeleton } from "@/components/ui/Feedback";
import { Input, Textarea } from "@/components/ui/Field";
import { api, errorDetails, errorMessage } from "@/lib/api/client";
import { useApi } from "@/lib/api/hooks";
import type { ApplicationDetail, ConfirmationSummary } from "@/lib/api/types";
import { formatDate } from "@/lib/format";

type Answer = { question: string; answer: string; status: string; sensitive: boolean; note?: string; required?: boolean };
type MatrixRow = { requirement: string; type: string; status: string; note?: string };

const MATRIX_TONE: Record<string, "success" | "accent" | "warning" | "neutral"> = { evidenced: "success",
  evidenced_needs_confirmation: "success", adjacent: "accent", interest_only: "neutral", gap: "neutral", needs_your_input: "warning" };

const TAILORING_PENDING = "AI tailoring in progress";

export default function ApplicationPage() {
  const { id } = useParams<{ id: string }>();
  const { data, mutate } = useApi<ApplicationDetail>(`/applications/${id}`, {
    // AI polish runs in the background after preparing; poll until the tailored revision lands.
    refreshInterval: (d) => (d?.package?.generation_notes === TAILORING_PENDING ? 4000 : 0) });
  const [cover, setCover] = useState("");
  const [resume, setResume] = useState("");
  const [answers, setAnswers] = useState<Answer[]>([]);
  const [summary, setSummary] = useState<ConfirmationSummary | null>(null);
  const [handoff, setHandoff] = useState<{ handoff_url?: string; message: string; submission_mode?: string } | null>(null);
  const [msg, setMsg] = useState<{ tone: "success" | "danger" | "warning"; text: string; items?: string[] } | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [reference, setReference] = useState("");
  const [cancelOpen, setCancelOpen] = useState(false);
  const [mode, setMode] = useState<"preview" | "edit">("preview");
  // Force a fresh email preview when the recipient changes (remounting alone can hit SWR's 2s de-duplication).
  const { mutate: refresh } = useSWRConfig();

  const pkg = data?.package;
  useEffect(() => {
    if (pkg) { setCover(pkg.cover_letter_text); setResume(pkg.resume_text); setAnswers(pkg.answers_json as Answer[]); }
  }, [pkg?.revision]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!data) return <Skeleton lines={10} />;

  const dirty = !!pkg && (cover !== pkg.cover_letter_text || resume !== pkg.resume_text ||
    JSON.stringify(answers) !== JSON.stringify(pkg.answers_json));
  const run = async (label: string, fn: () => Promise<unknown>, ok?: string) => {
    setBusy(label); setMsg(null);
    try { await fn(); await mutate(); if (ok) setMsg({ tone: "success", text: ok }); }
    catch (e) { setMsg({ tone: "danger", text: errorMessage(e), items: errorDetails(e)?.blocking_items as string[] | undefined }); }
    finally { setBusy(null); }
  };

  if (summary) {
    return (
      <>
        <PageHeader title="Confirm submission" description="Read everything below. This is exactly what will be submitted." />
        <ConfirmationPanel appId={id} summary={summary} onCancel={() => setSummary(null)}
          onDone={(r) => { setSummary(null); setHandoff(r); void mutate(); }} />
      </>
    );
  }

  return (
    <>
      <PageHeader title={`Application · ${data.listing ? `J-${data.listing.ref_number} ${data.listing.title}` : ""}`}
        description={`${data.listing?.employer_name ?? ""} · destination ${data.destination_domain ?? "unknown"}`}
        actions={<StatusBadge status={data.state} />} />
      {msg && <div className="mb-4"><Notice tone={msg.tone}>{msg.text}
        {msg.items && <ul className="mt-1 list-disc pl-5">{msg.items.map((i) => <li key={i}>{i}</li>)}</ul>}</Notice></div>}
      {handoff?.submission_mode === "email" && (
        <div className="mb-4"><Notice tone="success" title="Sending your application">{handoff.message} It&apos;s sent from
          your own mailbox, so it appears in your Sent folder. <Link href={`/applications/sent?application=${id}`}>Sent messages</Link></Notice></div>
      )}
      {data.submission_mode === "email" && data.state === "ready_for_review" && data.last_error_code?.startsWith("email_") && (
        <div className="mb-4"><Notice tone="warning" title="Your application email wasn't sent">{data.last_error_message}</Notice></div>
      )}
      {((handoff && handoff.submission_mode !== "email") || data.state === "needs_user_action") && (
        <div className="mb-4"><Notice tone="warning" title="Your action is needed">
          <p>{handoff?.message ?? data.required_user_action}</p>
          {data.submission_mode === "manual_handoff" && data.destination_url && (
            <div className="mt-3 space-y-2">
              <p>Official page: <strong>{data.destination_domain}</strong>{" "}
                <a href={data.destination_url} target="_blank" rel="noopener noreferrer">Open official application page</a></p>
              <div className="flex flex-wrap items-end gap-2">
                <div className="min-w-60"><Input label="Confirmation reference (optional)" value={reference} onChange={(e) => setReference(e.target.value)} /></div>
                <Button size="sm" variant="secondary" loading={busy === "mark"} onClick={() => run("mark",
                  () => api.post(`/applications/${id}/mark-submitted`, { reference: reference || null }), "Recorded as submitted by you.")}>
                  I submitted it</Button>
              </div>
            </div>
          )}
        </Notice></div>
      )}
      {data.state === "outcome_unknown" && data.submission_mode !== "email" && <div className="mb-4"><Notice tone="warning">We don’t know yet whether this went through.
        <Button size="sm" variant="secondary" className="ml-2" onClick={() => run("rec", () => api.post(`/applications/${id}/reconcile`))}>Check status</Button></Notice></div>}
      {pkg && (
        <div className="grid gap-4 lg:grid-cols-[1fr_320px]">
          <div className="space-y-4">
            <Card title={`Package · revision ${pkg.revision}`} actions={
              <div role="group" aria-label="View mode" className="flex gap-1">
                <Button size="sm" variant={mode === "preview" ? "primary" : "quiet"} aria-pressed={mode === "preview"} onClick={() => setMode("preview")}>Preview</Button>
                <Button size="sm" variant={mode === "edit" ? "primary" : "quiet"} aria-pressed={mode === "edit"} onClick={() => setMode("edit")}>Edit</Button>
              </div>}>
              <p className="text-xs text-text-muted">Tailored to this job from your CV and <Link href="/applicant">applicant details</Link>
                {pkg.generation_notes?.startsWith("Tailored with") ? " with AI assistance" : ""}. RolePilot never invents employers, dates,
                credentials, years of experience or results — review everything and edit freely before you submit.</p>
              {pkg.generation_notes === TAILORING_PENDING && <div className="mt-3"><Notice tone="info">
                AI is tailoring this package to the job — the polished version replaces this one in a moment. Wait before editing.</Notice></div>}
              {pkg.generation_notes?.startsWith("AI tailoring unavailable") && <div className="mt-3"><Notice tone="warning">
                The AI couldn’t tailor this package right now, so this is the standard version. Try “Regenerate” later.</Notice></div>}
              <div className="mt-3 space-y-4">
                {mode === "preview" ? (<>
                  <div><h3 className="mb-2 font-semibold">CV variant</h3><DocumentPreview label="CV variant" text={resume} /></div>
                  <div><h3 className="mb-2 font-semibold">Cover letter</h3><DocumentPreview label="Cover letter" text={cover} /></div>
                </>) : (<>
                  <Textarea label="CV variant" rows={18} value={resume} onChange={(e) => setResume(e.target.value)} />
                  <Textarea label="Cover letter" rows={14} value={cover} onChange={(e) => setCover(e.target.value)} />
                </>)}
                <fieldset className="space-y-3"><legend className="font-semibold">Answers</legend>
                  {answers.map((a, i) => (
                    <div key={a.question}>
                      <Textarea label={`${a.question}${a.required ? " (required)" : ""}`} rows={2} value={a.answer}
                        hint={a.sensitive ? "Declaration — never auto-answered. Answer only with what is true for you." : a.note}
                        onChange={(e) => setAnswers(answers.map((x, j) => (j === i ? { ...x, answer: e.target.value } : x)))} />
                    </div>))}</fieldset>
                <div className="flex flex-wrap gap-2">
                  <Button disabled={!dirty} loading={busy === "save"} onClick={() => run("save", () => api.patch(`/applications/${id}/package`, {
                    cover_letter_text: cover, resume_text: resume, answers: answers.map((a) => ({ question: a.question, answer: a.answer })) }),
                  "Saved a new revision. Any earlier confirmation is no longer valid.")}>Save revision</Button>
                  <Button variant="secondary" loading={busy === "concise"} onClick={() => run("concise",
                    () => api.patch(`/applications/${id}/package`, { instruction: "make the cover letter more concise" }), "Cover letter shortened.")}>
                    Make cover letter concise</Button>
                  <Button variant="secondary" loading={busy === "regen"} disabled={["submitting", "submitted", "outcome_unknown", "archived"].includes(data.state)}
                    onClick={() => run("regen", () => api.post(`/applications/${id}/regenerate`),
                      "Regenerated from your latest CV and applicant details. Any earlier confirmation is no longer valid.")}>
                    Regenerate with my latest details</Button>
                </div>
              </div>
            </Card>
            <Card title="Requirements vs. your evidence">
              <ul className="space-y-2 text-sm">{(pkg.requirement_matrix_json as MatrixRow[]).map((r) => (
                <li key={r.requirement} className="flex flex-wrap items-start gap-2">
                  <Badge tone={MATRIX_TONE[r.status] ?? "neutral"}>{r.status.replace(/_/g, " ")}</Badge>
                  <span>{r.requirement} <span className="text-xs text-text-muted">({r.type})</span>{r.note && <span className="block text-xs text-text-muted">{r.note}</span>}</span>
                </li>))}</ul>
            </Card>
          </div>
          <div className="space-y-4">
            <RecipientCard appId={id} onChanged={() => { void mutate(); void refresh(`/applications/${id}/email-preview`); }} />
            <EmailCard appId={id} state={data.state} mode={data.submission_mode}
              requiredAction={data.required_user_action} onChanged={() => void mutate()} />
            <Card title="Submit">
              <p className="text-sm text-text-muted">You’ll see the complete final package before anything is sent.</p>
              <Button className="mt-3 w-full" loading={busy === "req"} disabled={dirty || !["ready_for_review", "confirmed_for_submission"].includes(data.state)}
                onClick={() => run("req", async () => setSummary((await api.post<ConfirmationSummary>(`/applications/${id}/request-confirmation`)).data))}>
                Review final package</Button>
              {dirty && <p className="mt-2 text-xs text-warning-text">Save your edits first.</p>}
              <Button className="mt-2 w-full" variant="danger" onClick={() => setCancelOpen(true)}>Cancel application</Button>
            </Card>
            <ExportPanel appId={id} coverLetter={pkg.cover_letter_text} resume={pkg.resume_text} dirty={dirty}
              answers={(pkg.answers_json as Answer[]).map((a) => ({ question: a.question, answer: a.answer }))} />
            <Card title="Still needed">
              {(pkg.unresolved_questions as string[]).length === 0 ? <p className="text-sm text-text-muted">Nothing outstanding.</p> : (<>
                <ul className="list-disc space-y-1 pl-5 text-sm">{(pkg.unresolved_questions as string[]).map((q) => <li key={q}>{q}</li>)}</ul>
                <p className="mt-2 text-xs text-text-muted">Add missing details once on <Link href="/applicant">Applicant details</Link>, then
                  choose “Regenerate with my latest details”.</p></>)}
            </Card>
            <Card title="Claim checks">
              {(pkg.claim_validation as { text: string; issue: string; severity: string }[]).length === 0
                ? <p className="text-sm text-text-muted">Every claim traces to your CV, profile or verified facts.</p>
                : <ul className="space-y-1 text-sm">{(pkg.claim_validation as { text: string; issue: string; severity: string }[]).map((c, i) => (
                  <li key={i}><Badge tone={c.severity === "high" ? "danger" : "warning"} icon="alert">{c.issue}</Badge> <span className="text-text-muted">“{c.text}”</span></li>))}</ul>}
            </Card>
            <Card title="Checklist">
              <ul className="space-y-1 text-sm">{(pkg.checklist as { item: string; done: boolean }[]).map((c) => (
                <li key={c.item}><Badge tone={c.done ? "success" : "neutral"} icon={c.done ? "check" : "dot"}>{c.done ? "Done" : "To do"}</Badge> {c.item}</li>))}</ul>
            </Card>
            <Card title="History">
              <ul className="space-y-1 text-xs">{(data.events ?? []).map((e, i) => (
                <li key={i}>{formatDate(e.created_at)} · {e.event_type.replace(/_/g, " ")} ({e.actor_type})</li>))}</ul>
            </Card>
          </div>
        </div>
      )}
      <ConfirmDialog open={cancelOpen} title="Cancel this application?" confirmLabel="Cancel application" destructive
        onCancel={() => setCancelOpen(false)} onConfirm={() => { setCancelOpen(false);
          void run("cancel", async () => setMsg({ tone: "warning", text: (await api.post<{ message?: string; cancelled: boolean }>(`/applications/${id}/cancel`)).data.message ?? "Cancelled." })); }}>
        <p>Pending confirmations are invalidated and the application is archived. Anything already submitted can’t be withdrawn from here.</p>
      </ConfirmDialog>
    </>
  );
}
