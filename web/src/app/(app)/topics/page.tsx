"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { FlagList, StatusBadge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, PageHeader } from "@/components/ui/Card";
import { EmptyState, Notice, Skeleton } from "@/components/ui/Feedback";
import { Checkbox, Select } from "@/components/ui/Field";
import { AI_TIMEOUT, api, errorMessage } from "@/lib/api/client";
import { useApi } from "@/lib/api/hooks";
import type { Draft, Topic } from "@/lib/api/types";
import { formatDay } from "@/lib/format";

const COMPONENT_LABEL: Record<string, string> = { relevance: "Relevance", usefulness: "Usefulness",
  timeliness: "Timeliness", originality: "Originality", discussion: "Discussion", evidence: "Evidence" };

function TopicCard({ t, onChange }: { t: Topic; onChange: () => void }) {
  const router = useRouter();
  const [platforms, setPlatforms] = useState<string[]>(["linkedin"]);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const comps = (t.score_breakdown as { components?: Record<string, number> }).components ?? {};

  const act = async (label: string, fn: () => Promise<unknown>) => {
    setBusy(label);
    setError(null);
    try { await fn(); onChange(); } catch (e) { setError(errorMessage(e)); } finally { setBusy(null); }
  };
  const draft = () => act("draft", async () => {
    const drafts = (await api.post<Draft[]>("/drafts", { topic_id: t.id, platforms }, AI_TIMEOUT)).data;
    router.push(`/studio/${drafts[0]!.id}`);
  });

  return (
    <Card as="article" title={<span>{t.title}</span>}
      actions={<><StatusBadge status={t.research_status === "candidate" ? "needs_review" : t.research_status} />
        <span className="rounded-full bg-primary-soft px-2 py-0.5 text-sm font-semibold">Score {Math.round(t.score)}</span></>}>
      <p className="text-sm"><strong>Angle:</strong> {t.angle}</p>
      <p className="mt-1 text-sm text-text-muted">{t.why_it_matters}</p>
      <p className="mt-1 text-xs text-text-muted">Pillar: {t.content_pillar} · Format: {t.suggested_format} · Audience: {t.target_audience}
        {t.publication_date && ` · Published ${formatDay(t.publication_date)}`}{t.event_date && ` · Event ${formatDay(t.event_date)}`}</p>
      <div className="mt-2"><FlagList flags={[...t.risk_flags as string[], ...t.exclusion_reasons as string[]]} /></div>
      {(t.uncertainty_flags as string[]).length > 0 && (
        <p className="mt-2 text-xs text-warning-text">Uncertainty: {(t.uncertainty_flags as string[]).join("; ")}</p>)}
      <details className="mt-2 text-sm">
        <summary className="cursor-pointer text-primary">Score breakdown & sources</summary>
        <dl className="mt-2 grid grid-cols-2 gap-1 sm:grid-cols-3">
          {Object.entries(comps).map(([k, v]) => (
            <div key={k} className="flex justify-between rounded bg-surface-muted px-2 py-1"><dt>{COMPONENT_LABEL[k] ?? k}</dt><dd>{v}</dd></div>
          ))}
        </dl>
        <ul className="mt-2 space-y-1">
          {(t.source_references as { url: string; title: string; publisher?: string; reliability?: string }[]).map((s) => (
            <li key={s.url}><a href={s.url} target="_blank" rel="noopener noreferrer">{s.title}</a>
              <span className="text-xs text-text-muted"> · {s.publisher} · reliability {s.reliability}</span></li>
          ))}
        </ul>
      </details>
      {error && <p role="alert" className="mt-2 text-sm text-danger-text">{error}</p>}
      {t.research_status !== "excluded" && (
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <fieldset className="flex gap-3" aria-label="Platforms">
            {["linkedin", "facebook", "x"].map((p) => (
              <Checkbox key={p} label={p} checked={platforms.includes(p)}
                onChange={(e) => setPlatforms(e.target.checked ? [...platforms, p] : platforms.filter((x) => x !== p))} />
            ))}
          </fieldset>
          <Button size="sm" onClick={draft} loading={busy === "draft"} disabled={!platforms.length}>Draft posts</Button>
          <Button size="sm" variant="secondary" loading={busy === "save"} onClick={() => act("save", () => api.post(`/topics/${t.id}/action`, { action: "save" }))}>Save</Button>
          <Button size="sm" variant="quiet" loading={busy === "alt"} onClick={() => act("alt", () => api.post(`/topics/${t.id}/alternatives`, undefined, AI_TIMEOUT))}>Alternative angles</Button>
          <Button size="sm" variant="danger" loading={busy === "reject"} onClick={() => act("reject", () => api.post(`/topics/${t.id}/action`, { action: "reject" }))}>Reject</Button>
        </div>
      )}
    </Card>
  );
}

export default function TopicsPage() {
  const [status, setStatus] = useState("");
  const { data, mutate } = useApi<Topic[]>(`/topics?limit=100${status ? `&status=${status}` : ""}`);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const discover = async () => {
    setBusy(true);
    setError(null);
    try { await api.post("/topics/discover", undefined, AI_TIMEOUT); await mutate(); } catch (e) { setError(errorMessage(e)); }
    finally { setBusy(false); }
  };
  return (
    <>
      <PageHeader title="Discover Topics" description="Research-backed ideas ranked by relevance to your approved pillars. Scores explain themselves; weak evidence is excluded."
        actions={<Button onClick={discover} loading={busy}>Discover topics</Button>} />
      {error && <div className="mb-4"><Notice tone="danger">{error}</Notice></div>}
      <div className="mb-4 max-w-xs">
        <Select label="Show" value={status} onChange={(e) => setStatus(e.target.value)} options={[
          { value: "", label: "Active candidates" }, { value: "saved", label: "Saved" }, { value: "used", label: "Used" },
          { value: "excluded", label: "Excluded" }, { value: "duplicate", label: "Duplicates" }, { value: "rejected", label: "Rejected" }]} />
      </div>
      {!data ? <Skeleton lines={6} /> : data.length === 0 ? (
        <EmptyState title="No topics yet">Approve at least one content pillar in My Knowledge, then discover topics.</EmptyState>
      ) : <div className="space-y-4">{data.map((t) => <TopicCard key={t.id} t={t} onChange={() => mutate()} />)}</div>}
    </>
  );
}
