"use client";

import Link from "next/link";
import { useState } from "react";

import { Badge, StatusBadge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, PageHeader } from "@/components/ui/Card";
import { Notice, Skeleton } from "@/components/ui/Feedback";
import { Input, Textarea } from "@/components/ui/Field";
import { api, errorMessage } from "@/lib/api/client";
import { useApi } from "@/lib/api/hooks";
import type { JobSource, SearchRun } from "@/lib/api/types";
import { formatDate } from "@/lib/format";

export default function SourcesPage() {
  const { data, mutate } = useApi<JobSource[]>("/jobs/sources");
  const { data: runs } = useApi<SearchRun[]>("/jobs/search-runs?limit=20");
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState<{ tone: "success" | "danger"; text: string } | null>(null);
  const [manual, setManual] = useState({ url: "", text: "" });

  const act = async (fn: () => Promise<unknown>, ok: string) => {
    setMsg(null);
    try { await fn(); await mutate(); setMsg({ tone: "success", text: ok }); } catch (e) { setMsg({ tone: "danger", text: errorMessage(e) }); }
  };
  if (!data) return <Skeleton lines={8} />;

  return (
    <>
      <PageHeader title="Job sources" description="Each source declares exactly what it can do. Sources stay disabled until their terms and authorization are reviewed; unsupported capabilities are never simulated." />
      {msg && <div className="mb-4"><Notice tone={msg.tone}>{msg.text}</Notice></div>}
      <div className="space-y-3">
        {data.map((s) => (
          <Card key={s.id} title={s.display_name} actions={<>
            <StatusBadge status={s.paused ? "paused" : s.enabled ? s.health_status : "skipped"} />
            <Badge tone={s.terms_review_status === "approved" ? "success" : s.terms_review_status === "rejected" ? "danger" : "warning"}>
              Terms: {s.terms_review_status}</Badge></>}>
            <p className="text-sm">Capabilities: {Object.entries(s.capabilities_json).map(([k, v]) => `${k.replace("_", " ")} ${v ? "✓" : "✗"}`).join(" · ")}</p>
            <p className="mt-1 text-xs text-text-muted">Rate policy: {JSON.stringify(s.rate_limit_policy)} · last success {formatDate(s.last_success_at)}
              {s.last_error_code && ` · last error ${s.last_error_code}`}</p>
            {s.terms_url && <p className="mt-1 text-xs"><a href={s.terms_url} target="_blank" rel="noopener noreferrer">Terms / documentation</a></p>}
            {s.terms_review_notes && <p className="mt-1 text-xs text-text-muted">Review notes: {s.terms_review_notes}</p>}
            <div className="mt-3 flex flex-wrap items-end gap-2">
              {s.terms_review_status !== "approved" && (
                <>
                  <div className="min-w-64 flex-1"><Textarea label="Terms review notes" rows={2} value={notes[s.id] ?? ""}
                    onChange={(e) => setNotes({ ...notes, [s.id]: e.target.value })} hint="What you checked: API terms, quotas, attribution, regions" /></div>
                  <Button size="sm" variant="secondary" disabled={(notes[s.id] ?? "").length < 10}
                    onClick={() => act(() => api.post(`/jobs/sources/${s.id}/terms-review`, { status: "approved", notes: notes[s.id] }), "Review recorded.")}>Record approval</Button>
                </>
              )}
              {s.terms_review_status === "approved" && <Button size="sm" variant="secondary"
                onClick={() => act(() => api.post(`/jobs/sources/${s.id}/enable`, { enabled: !s.enabled }), s.enabled ? "Disabled." : "Enabled.")}>
                {s.enabled ? "Disable" : "Enable"}</Button>}
              {s.enabled && <Button size="sm" variant="quiet"
                onClick={() => act(() => api.post(`/jobs/sources/${s.id}/pause`, { paused: !s.paused }), s.paused ? "Resumed." : "Paused.")}>
                {s.paused ? "Resume" : "Pause"}</Button>}
            </div>
          </Card>
        ))}
      </div>
      <Card title="Add a listing manually" className="mt-6">
        <p className="text-sm text-text-muted">For sources without authorized access (e.g. LinkedIn or X job posts), paste the URL and optionally the text.
          To also draft a CV and cover letter for it, use <Link href="/jobs/import">Apply from link</Link>.</p>
        <div className="mt-3 space-y-3">
          <Input label="Listing URL" value={manual.url} onChange={(e) => setManual({ ...manual, url: e.target.value })} />
          <Textarea label="Listing text (optional)" rows={4} value={manual.text} onChange={(e) => setManual({ ...manual, text: e.target.value })} />
          <Button variant="secondary" disabled={!manual.url} onClick={() => act(() => api.post("/jobs/manual", { url: manual.url,
            text: manual.text || null }), "Listing added as unverified.")}>Add listing</Button>
        </div>
      </Card>
      <Card title="Recent runs" className="mt-6">
        <ul className="divide-y divide-border text-sm">{(runs ?? []).map((r) => (
          <li key={r.id} className="flex flex-wrap justify-between gap-2 py-2"><span>{r.trigger_type} · {formatDate(r.created_at)} · {r.result_count} results ({r.new_count} new)</span>
            <span><StatusBadge status={r.status} />{r.error_summary && <span className="ml-2 text-xs text-text-muted">{r.error_summary}</span>}</span></li>))}</ul>
      </Card>
    </>
  );
}
