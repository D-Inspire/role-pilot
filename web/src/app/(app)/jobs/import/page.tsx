"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense } from "react";

import { LinkImport } from "@/components/jobs/LinkImport";
import { StatusBadge } from "@/components/ui/Badge";
import { Card, PageHeader } from "@/components/ui/Card";
import { useApi } from "@/lib/api/hooks";
import type { LinkHistoryItem } from "@/lib/api/types";
import { relativeTime } from "@/lib/format";

const HISTORY_LABEL: Record<string, string> = { needs_text: "Needs the job text", imported: "Saved",
  prepared: "Application drafted", failed: "Couldn't read" };

function ApplyFromLink() {
  const router = useRouter();
  const initialUrl = useSearchParams().get("url") ?? "";
  const { data: history } = useApi<LinkHistoryItem[]>("/jobs/import-link/history");
  return (
    <>
      <PageHeader title="Apply from link" description="Found a job somewhere else? Paste its link. RolePilot reads it, you check the details, and it drafts a CV and cover letter for that job. Nothing is sent until you confirm." />
      <LinkImport initialUrl={initialUrl} onImported={(r) => router.push(r.application_id ? `/applications/${r.application_id}` : `/jobs/${r.job_id}`)} />
      {history && history.length > 0 && (
        <Card title="Links you've pasted" className="mt-6">
          <ul className="divide-y divide-border text-sm">
            {history.map((h) => (
              <li key={h.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                <div className="min-w-0">
                  {h.application_id ? <Link href={`/applications/${h.application_id}`} className="font-medium">{h.title ?? h.url}</Link>
                    : h.job_id ? <Link href={`/jobs/${h.job_id}`} className="font-medium">{h.title ?? h.url}</Link>
                    : <span className="break-all font-medium">{h.url}</span>}
                  <p className="text-xs text-text-muted">{h.employer ? `${h.employer} · ` : ""}{relativeTime(h.updated_at)}</p>
                </div>
                {h.application_state ? <StatusBadge status={h.application_state} />
                  : <span className="text-xs text-text-muted">{HISTORY_LABEL[h.status] ?? h.status}</span>}
              </li>
            ))}
          </ul>
        </Card>
      )}
    </>
  );
}

export default function ApplyFromLinkPage() {
  return <Suspense><ApplyFromLink /></Suspense>;
}
