"use client";

import Link from "next/link";

import { Badge, StatusBadge } from "@/components/ui/Badge";
import { PageHeader } from "@/components/ui/Card";
import { EmptyState, Skeleton } from "@/components/ui/Feedback";
import { useApi } from "@/lib/api/hooks";
import type { Application } from "@/lib/api/types";
import { formatDate } from "@/lib/format";

export default function ApplicationsPage() {
  const { data } = useApi<Application[]>("/applications");
  return (
    <>
      <PageHeader title="Applications" description="Prepared packages, confirmations and outcomes. Submission always requires your explicit confirmation."
        actions={<>
          <Link href="/applications/sent" className="inline-flex min-h-11 items-center px-3">Sent messages</Link>
          <Link href="/jobs/import" className="inline-flex min-h-11 items-center rounded-md bg-primary px-4 text-sm font-medium text-on-primary hover:bg-primary-hover">Apply from link</Link></>} />
      {!data ? <Skeleton /> : data.length === 0 ? <EmptyState title="No applications yet">Prepare one from a job in Remote Jobs, or paste a job link with Apply from link.</EmptyState> : (
        <ul className="divide-y divide-border rounded-md border border-border bg-surface">
          {data.map((a) => (
            <li key={a.id} className="flex flex-wrap items-center justify-between gap-2 p-3">
              <div><Link href={`/applications/${a.id}`} className="font-medium">{a.destination_domain ?? "Application"}</Link>
                <p className="text-xs text-text-muted">updated {formatDate(a.updated_at)}{a.submitted_at && ` · submitted ${formatDate(a.submitted_at)}`}
                  {a.outcome_status === "user_reported" && " (reported by you)"}</p></div>
              <span className="flex items-center gap-2">{a.origin === "pasted_link" && <Badge tone="neutral">From a link</Badge>}
                <StatusBadge status={a.state} /></span>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
