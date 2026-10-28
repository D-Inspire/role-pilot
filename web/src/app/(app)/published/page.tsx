"use client";

import Link from "next/link";
import { useState } from "react";

import { StatusBadge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, PageHeader } from "@/components/ui/Card";
import { EmptyState, Notice, Skeleton } from "@/components/ui/Feedback";
import { Select } from "@/components/ui/Field";
import { api, errorMessage } from "@/lib/api/client";
import { useApi } from "@/lib/api/hooks";
import type { PublishingJob } from "@/lib/api/types";
import { formatDate } from "@/lib/format";

export default function PublishedPage() {
  const [status, setStatus] = useState("");
  const { data, mutate } = useApi<PublishingJob[]>(`/publishing/jobs?limit=200${status ? `&status=${status}` : ""}`);
  const [msg, setMsg] = useState<string | null>(null);

  const act = async (fn: () => Promise<unknown>) => {
    setMsg(null);
    try { await fn(); await mutate(); } catch (e) { setMsg(errorMessage(e)); }
  };

  return (
    <>
      <PageHeader title="Published Posts" description="Every publishing attempt and its traceable outcome." />
      <div className="mb-4 max-w-xs"><Select label="Status" value={status} onChange={(e) => setStatus(e.target.value)}
        options={[{ value: "", label: "All" }, ...["published", "scheduled", "failed", "outcome_unknown", "blocked", "cancelled"]
          .map((s) => ({ value: s, label: s.replace("_", " ") }))]} /></div>
      {msg && <div className="mb-4"><Notice tone="danger">{msg}</Notice></div>}
      {!data ? <Skeleton /> : data.length === 0 ? <EmptyState title="No publishing activity yet" /> : (
        <div className="space-y-3">
          {data.map((j) => (
            <Card as="article" key={j.id} title={<span className="text-md">{j.platform} · {j.trigger === "auto" ? "automatic" : "manual"}</span>}
              actions={<StatusBadge status={j.status} />}>
              <p className="text-sm text-text-muted">Revision {j.revision_number} · attempts {j.attempt_count} ·{" "}
                {j.published_at ? `published ${formatDate(j.published_at)}` : `scheduled ${formatDate(j.scheduled_at)}`}</p>
              {j.last_error_message && <p className="mt-1 text-sm">{j.last_error_message}</p>}
              <div className="mt-3 flex flex-wrap gap-2">
                <Link href={`/studio/${j.draft_id}`} className="inline-flex min-h-9 items-center">Open draft</Link>
                {j.external_url && j.external_url.startsWith("https://") &&
                  <a href={j.external_url} target="_blank" rel="noopener noreferrer" className="inline-flex min-h-9 items-center">View post</a>}
                {j.status === "outcome_unknown" && (
                  <>
                    <Button size="sm" variant="secondary" onClick={() => act(() => api.post(`/publishing/jobs/${j.id}/reconcile`))}>
                      Check the platform</Button>
                    <Button size="sm" variant="quiet" onClick={() => act(() => api.post(`/publishing/jobs/${j.id}/resolve`, { outcome: "published" }))}>
                      It was published</Button>
                    <Button size="sm" variant="quiet" onClick={() => act(() => api.post(`/publishing/jobs/${j.id}/resolve`, { outcome: "not_published" }))}>
                      It wasn’t published — retry</Button>
                  </>
                )}
              </div>
            </Card>
          ))}
        </div>
      )}
    </>
  );
}
