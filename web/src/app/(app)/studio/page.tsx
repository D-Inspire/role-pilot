"use client";

import { useState } from "react";

import { DraftRow } from "@/components/studio/DraftRow";
import { PageHeader } from "@/components/ui/Card";
import { EmptyState, Skeleton } from "@/components/ui/Feedback";
import { Select } from "@/components/ui/Field";
import { useApi } from "@/lib/api/hooks";
import type { Draft } from "@/lib/api/types";

export default function StudioPage() {
  const [status, setStatus] = useState("");
  const [platform, setPlatform] = useState("");
  const qs = new URLSearchParams();
  if (status) qs.append("status", status);
  if (platform) qs.append("platform", platform);
  const { data } = useApi<Draft[]>(`/drafts?${qs.toString()}`);
  return (
    <>
      <PageHeader title="Content Studio" description="Every draft, with its sources, risk checks and revision history." />
      <div className="mb-4 grid max-w-lg gap-3 sm:grid-cols-2">
        <Select label="Status" value={status} onChange={(e) => setStatus(e.target.value)}
          options={[{ value: "", label: "All" }, ...["needs_review", "approved", "scheduled", "published", "failed", "rejected", "cancelled"]
            .map((s) => ({ value: s, label: s.replace("_", " ") }))]} />
        <Select label="Platform" value={platform} onChange={(e) => setPlatform(e.target.value)}
          options={[{ value: "", label: "All" }, { value: "linkedin", label: "LinkedIn" }, { value: "facebook", label: "Facebook" },
            { value: "x", label: "X" }]} />
      </div>
      {!data ? <Skeleton /> : data.length === 0 ? <EmptyState title="No drafts">Pick a topic in Discover Topics to draft posts.</EmptyState>
        : <ul className="divide-y divide-border rounded-md border border-border bg-surface">{data.map((d) => <DraftRow key={d.id} d={d} />)}</ul>}
    </>
  );
}
