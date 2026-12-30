"use client";

import Link from "next/link";
import { useState } from "react";

import { CommandBox } from "@/components/jobs/CommandBox";
import { Badge, ScorePill, StatusBadge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { PageHeader } from "@/components/ui/Card";
import { EmptyState, Notice, Skeleton } from "@/components/ui/Feedback";
import { Checkbox, Input, Select } from "@/components/ui/Field";
import { api, errorMessage } from "@/lib/api/client";
import { useApi } from "@/lib/api/hooks";
import type { JobList } from "@/lib/api/types";
import { relativeTime } from "@/lib/format";

const ELIGIBILITY: Record<string, string> = { explicit_worldwide: "Worldwide (stated)", explicit_regions: "Regions stated",
  restricted: "Restricted", unclear: "Eligibility unclear" };

export default function JobsPage() {
  const [q, setQ] = useState("");
  const [sort, setSort] = useState("score");
  const [eligibility, setEligibility] = useState("");
  const [showExcluded, setShowExcluded] = useState(false);
  const [page, setPage] = useState(1);
  const params = new URLSearchParams({ sort, page: String(page), page_size: "25", include_excluded: String(showExcluded) });
  if (q) params.set("q", q);
  if (eligibility) params.set("eligibility", eligibility);
  const { data, mutate } = useApi<JobList>(`/jobs?${params.toString()}`);
  const [msg, setMsg] = useState<{ tone: "success" | "danger"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const runNow = async () => {
    setBusy(true); setMsg(null);
    try {
      const r = (await api.post<{ sources: number }>("/jobs/search-runs", {})).data;
      setMsg(r.sources > 0
        ? { tone: "success", text: `Searching ${r.sources} enabled source(s). Results appear as they arrive.` }
        : { tone: "danger", text: "No job sources are enabled yet. Open Sources, approve the terms for a source such as Remotive, then enable it." });
      setTimeout(() => mutate(), 1500);
    } catch (e) { setMsg({ tone: "danger", text: errorMessage(e) }); } finally { setBusy(false); }
  };

  return (
    <>
      <PageHeader title="Remote Jobs" description="Discover broadly, verify carefully, rank transparently. Nothing is ever submitted without your explicit confirmation."
        actions={<>
          <Link href="/jobs/preferences" className="inline-flex min-h-11 items-center px-3">Preferences</Link>
          <Link href="/jobs/sources" className="inline-flex min-h-11 items-center px-3">Sources</Link>
          <Link href="/applications" className="inline-flex min-h-11 items-center px-3">Applications</Link>
          <Link href="/jobs/import" className="inline-flex min-h-11 items-center rounded-md border border-primary/50 bg-primary-soft px-4 text-sm font-medium text-text hover:border-primary">Apply from link</Link>
          <Button onClick={runNow} loading={busy}>Run search now</Button></>} />
      <div className="mb-6"><CommandBox onExecuted={() => mutate()} /></div>
      {msg && <div className="mb-4"><Notice tone={msg.tone}>{msg.text}</Notice></div>}
      <div className="mb-4 grid gap-3 sm:grid-cols-4 sm:items-end">
        <Input label="Search title or employer" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} />
        <Select label="Sort" value={sort} onChange={(e) => setSort(e.target.value)} options={[
          { value: "score", label: "Best fit" }, { value: "posted", label: "Newest posted" }, { value: "first_seen", label: "Recently found" }]} />
        <Select label="Eligibility" value={eligibility} onChange={(e) => setEligibility(e.target.value)} options={[
          { value: "", label: "Any" }, ...Object.entries(ELIGIBILITY).map(([value, label]) => ({ value, label }))]} />
        <Checkbox label="Show excluded jobs" checked={showExcluded} onChange={(e) => setShowExcluded(e.target.checked)} />
      </div>
      {!data ? <Skeleton lines={6} /> : data.items.length === 0 ? (
        <EmptyState title="No matches yet">Set your preferences and run a search. Sources stay off until their terms are reviewed.</EmptyState>
      ) : (
        <>
          <ul className="space-y-3">
            {data.items.map(({ listing: l, match: m, is_new, application_state }) => (
              <li key={l.id} className="rounded-md border border-border bg-surface p-4 shadow-soft">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="min-w-0">
                    <Link href={`/jobs/${l.id}`} className="font-semibold">J-{l.ref_number} · {l.title}</Link>
                    <p className="text-sm text-text-muted">{l.employer_name} · {l.compensation_text ?? "compensation not stated"} · seen {relativeTime(l.last_seen_at)}</p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    {is_new && <Badge tone="info">New</Badge>}
                    {l.verification_status === "unverified" && <Badge tone="warning" icon="question">Unverified</Badge>}
                    {l.risk_level !== "low" && <StatusBadge status={l.listing_status === "blocked_suspected_fraud" ? "blocked_suspected_fraud" : "needs_review"} />}
                    {application_state && <StatusBadge status={application_state} />}
                    <ScorePill score={m.score} excluded={m.hard_excluded} />
                  </div>
                </div>
                <p className="mt-2 text-sm"><Badge tone={l.eligibility_status === "unclear" ? "warning" : "neutral"}>
                  {ELIGIBILITY[l.eligibility_status] ?? l.eligibility_status}</Badge>
                  <span className="ml-2 text-text-muted">“{l.eligibility_text ?? "location not stated"}”</span></p>
                <p className="mt-1 text-sm text-text-muted">{m.explanation}</p>
                {m.hard_excluded && <p className="mt-1 text-sm text-danger-text">Excluded: {(m.exclusion_reasons as string[]).join(", ")}</p>}
              </li>
            ))}
          </ul>
          <div className="mt-4 flex items-center justify-between text-sm">
            <span>{data.total} jobs</span>
            <div className="flex gap-2">
              <Button size="sm" variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</Button>
              <Button size="sm" variant="secondary" disabled={page * 25 >= data.total} onClick={() => setPage(page + 1)}>Next</Button>
            </div>
          </div>
        </>
      )}
    </>
  );
}
