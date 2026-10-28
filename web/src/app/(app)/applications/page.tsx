"use client";

import Link from "next/link";

import { StatusBadge } from "@/components/ui/Badge";
import { PageHeader } from "@/components/ui/Card";
import { EmptyState, Skeleton } from "@/components/ui/Feedback";
import { useApi } from "@/lib/api/hooks";
import type { Application } from "@/lib/api/types";
import { formatDate } from "@/lib/format";

export default function ApplicationsPage() {
  const { data } = useApi<Application[]>("/applications");
  return (
    <>
      <PageHeader title="Applications" description="Prepared packages, confirmations and outcomes. Submission always requires your explicit confirmation." />
      {!data ? <Skeleton /> : data.length === 0 ? <EmptyState title="No applications yet">Prepare one from a job in Remote Jobs.</EmptyState> : (
        <ul className="divide-y divide-border rounded-md border border-border bg-surface">
          {data.map((a) => (
            <li key={a.id} className="flex flex-wrap items-center justify-between gap-2 p-3">
              <div><Link href={`/applications/${a.id}`} className="font-medium">{a.destination_domain ?? "Application"}</Link>
                <p className="text-xs text-text-muted">updated {formatDate(a.updated_at)}{a.submitted_at && ` · submitted ${formatDate(a.submitted_at)}`}
                  {a.outcome_status === "user_reported" && " (reported by you)"}</p></div>
              <StatusBadge status={a.state} />
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
