"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useState } from "react";

import { ScoreBreakdown } from "@/components/jobs/ScoreBreakdown";
import { Badge, ScorePill, StatusBadge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, PageHeader } from "@/components/ui/Card";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { Notice, Skeleton } from "@/components/ui/Feedback";
import { Select } from "@/components/ui/Field";
import { api, errorCode, errorMessage, postIdempotent } from "@/lib/api/client";
import { useApi } from "@/lib/api/hooks";
import type { Application, JobDetail } from "@/lib/api/types";
import { formatDate } from "@/lib/format";

type Flag = { code: string; severity: string; detail: string; evidence?: string };

export default function JobDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { data, mutate } = useApi<JobDetail>(`/jobs/${id}`);
  const [msg, setMsg] = useState<{ tone: "success" | "danger" | "warning"; text: string } | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [riskPrompt, setRiskPrompt] = useState(false);
  const [openOfficial, setOpenOfficial] = useState(false);
  const [fb, setFb] = useState("relevant");
  if (!data) return <Skeleton lines={10} />;
  const { listing: l, match: m } = data;
  const flags = l.risk_flags as Flag[];

  const act = async (label: string, fn: () => Promise<unknown>, ok: string) => {
    setBusy(label); setMsg(null);
    try { await fn(); await mutate(); setMsg({ tone: "success", text: ok }); }
    catch (e) { setMsg({ tone: "danger", text: errorMessage(e) }); } finally { setBusy(null); }
  };
  const prepare = async (ack = false) => {
    setBusy("prepare"); setMsg(null);
    try {
      const app = await postIdempotent<Application>(`/jobs/${id}/prepare-application`, { acknowledge_risk: ack });
      router.push(`/applications/${app.id}`);
    } catch (e) {
      if (errorCode(e) === "suspected_fraud") setRiskPrompt(true);
      else setMsg({ tone: "danger", text: errorMessage(e) });
    } finally { setBusy(null); }
  };

  return (
    <>
      <PageHeader title={`J-${l.ref_number} · ${l.title}`} description={`${l.employer_name}${l.employer_domain ? ` · ${l.employer_domain}` : ""}`}
        actions={<><StatusBadge status={l.listing_status} /><ScorePill score={m.score} excluded={m.hard_excluded} /></>} />
      {msg && <div className="mb-4"><Notice tone={msg.tone}>{msg.text}</Notice></div>}
      <div className="grid gap-4 lg:grid-cols-[1fr_340px]">
        <div className="space-y-4">
          <Card title="Why it matches">
            <p className="text-sm">{m.explanation}</p>
            <div className="mt-3 flex flex-wrap gap-1.5">
              {(m.matched_skills as string[]).map((s) => <Badge key={s} tone="success" icon="check">{s}</Badge>)}
              {(m.adjacent_skills as string[]).map((s) => <Badge key={s} tone="accent">{s} (adjacent)</Badge>)}
              {(m.missing_skills as string[]).map((s) => <Badge key={s} tone="neutral" icon="dot">{s} (missing)</Badge>)}
            </div>
            {m.hard_excluded && <p className="mt-3 text-sm text-danger-text">Excluded by your rules: {(m.exclusion_reasons as string[]).join(", ")}</p>}
          </Card>
          <Card title="Location eligibility">
            <p className="text-sm">Employer’s exact wording: <strong>“{l.eligibility_text ?? "not stated"}”</strong></p>
            <p className="mt-1 text-sm text-text-muted">Status: {l.eligibility_status.replace(/_/g, " ")} · Remote: {l.remote_status}
              {(l.eligible_regions as string[]).length > 0 && ` · Regions: ${(l.eligible_regions as string[]).join(", ")}`}</p>
            {l.eligibility_status === "unclear" && <p className="mt-2 text-sm text-warning-text">RolePilot never assumes you’re eligible. Check with the employer.</p>}
          </Card>
          <Card title="Requirements">
            <h3 className="text-sm font-semibold">Required</h3>
            <ul className="mt-1 list-disc pl-5 text-sm">{(data.requirements_required as string[]).map((r) => <li key={r}>{r}</li>)}</ul>
            {(data.requirements_preferred as string[]).length > 0 && <>
              <h3 className="mt-3 text-sm font-semibold">Preferred</h3>
              <ul className="mt-1 list-disc pl-5 text-sm">{(data.requirements_preferred as string[]).map((r) => <li key={r}>{r}</li>)}</ul></>}
          </Card>
          <Card title="Listing (as published by the source)">
            {l.injection_suspected && <Notice tone="warning">This listing contains instructions aimed at automated tools. They are shown as text and ignored.</Notice>}
            <p className="prose-draft mt-2 text-sm">{data.description_text}</p>
          </Card>
        </div>
        <div className="space-y-4">
          <Card title="Actions">
            <div className="space-y-2">
              <Button className="w-full" onClick={() => prepare(false)} loading={busy === "prepare"}
                disabled={["expired", "closed"].includes(l.listing_status)}>
                {data.application_id ? "Re-prepare application" : "Prepare application"}</Button>
              <p className="text-xs text-text-muted">Preparing builds a draft package for your review. It never submits anything.</p>
              {data.application_id && <Link href={`/applications/${data.application_id}`} className="block">Open application review</Link>}
              <Button className="w-full" variant="secondary" onClick={() => setOpenOfficial(true)}>Open official listing</Button>
              <Button className="w-full" variant="secondary" loading={busy === "save"}
                onClick={() => act("save", () => api.post(`/jobs/${id}/save`), "Saved to your shortlist.")}>Save</Button>
              <Button className="w-full" variant="danger" loading={busy === "dismiss"}
                onClick={() => act("dismiss", () => api.post(`/jobs/${id}/dismiss`, {}), "Dismissed.")}>Dismiss</Button>
            </div>
          </Card>
          <Card title="Score breakdown"><ScoreBreakdown breakdown={m.score_breakdown_json} /></Card>
          <Card title="Risk signals">
            {flags.length === 0 ? <p className="text-sm text-text-muted">No warning signs found. Still verify the employer yourself.</p> : (
              <ul className="space-y-2 text-sm">{flags.map((f) => (
                <li key={f.code}><Badge tone={f.severity === "high" ? "danger" : f.severity === "warning" ? "warning" : "neutral"}
                  icon={f.severity === "info" ? "dot" : "alert"}>{f.detail}</Badge>
                  {f.evidence && <p className="mt-1 text-xs text-text-muted">Evidence: “{f.evidence}”</p>}</li>))}</ul>)}
            <p className="mt-2 text-xs text-text-muted">These are possible indicators, not a determination that the listing is fraudulent.</p>
          </Card>
          <Card title="Source & freshness">
            <ul className="space-y-1 text-sm">
              <li>Posted: {formatDate(l.posted_at)}</li><li>Deadline: {formatDate(l.deadline_at)}</li>
              <li>Last checked: {formatDate(l.last_checked_at)}</li><li>Verification: {l.verification_status}</li>
              {data.provenance.map((p) => <li key={p.source_url} className="truncate">Source: <a href={p.source_url} target="_blank" rel="noopener noreferrer">{p.source_url}</a></li>)}
            </ul>
          </Card>
          <Card title="Feedback">
            <Select label="This job is…" value={fb} onChange={(e) => setFb(e.target.value)} options={["relevant", "not_relevant", "applied",
              "interview", "rejected", "offer", "scam"].map((v) => ({ value: v, label: v.replace("_", " ") }))} />
            <Button className="mt-2" size="sm" variant="secondary" onClick={() => act("fb", () => api.post(`/jobs/${id}/feedback`, { label: fb }),
              "Thanks — this tunes ranking only; your exclusion rules stay as you set them.")}>Send feedback</Button>
          </Card>
        </div>
      </div>
      <ConfirmDialog open={riskPrompt} title="This listing shows strong scam signals" confirmLabel="I verified the employer — prepare anyway"
        destructive onCancel={() => setRiskPrompt(false)} onConfirm={() => { setRiskPrompt(false); void prepare(true); }}>
        <p>Review the risk signals first. Never pay fees, send bank details or identity documents before a real interview.</p>
      </ConfirmDialog>
      <ConfirmDialog open={openOfficial} title="Open the official listing?" confirmLabel="Open in new tab" onCancel={() => setOpenOfficial(false)}
        onConfirm={() => { setOpenOfficial(false); window.open(l.canonical_url, "_blank", "noopener,noreferrer"); }}>
        <p>You’ll go to <strong>{new URL(l.canonical_url).hostname}</strong>. Check that it matches the employer before entering any details.</p>
      </ConfirmDialog>
    </>
  );
}
