"use client";

import Link from "next/link";

import { DraftRow } from "@/components/studio/DraftRow";
import { StatusBadge } from "@/components/ui/Badge";
import { Card, PageHeader } from "@/components/ui/Card";
import { EmptyState, Skeleton } from "@/components/ui/Feedback";
import { useApi } from "@/lib/api/hooks";
import type { Draft } from "@/lib/api/types";
import { relativeTime } from "@/lib/format";

type Queue = {
  drafts: Draft[];
  applications: { id: string; state: string; job_ref: string; title: string; employer: string;
    destination_domain: string | null; updated_at: string }[];
};

export default function ApprovalsPage() {
  const { data } = useApi<Queue>("/approvals/queue", { refreshInterval: 30_000 });
  if (!data) return <Skeleton lines={6} />;
  return (
    <>
      <PageHeader title="Approval Queue" description="Posts wait here for your approval; application packages wait for your review. Nothing leaves without you." />
      <div className="space-y-6">
        <Card title={`Drafts awaiting approval (${data.drafts.length})`}>
          {data.drafts.length ? <ul className="divide-y divide-border">{data.drafts.map((d) => <DraftRow key={d.id} d={d} />)}</ul>
            : <EmptyState title="All caught up">No drafts are waiting.</EmptyState>}
        </Card>
        <Card title={`Applications to review (${data.applications.length})`}>
          {data.applications.length ? (
            <ul className="divide-y divide-border">{data.applications.map((a) => (
              <li key={a.id} className="flex flex-wrap items-center justify-between gap-2 p-3">
                <div><Link href={`/applications/${a.id}`} className="font-medium">{a.job_ref} · {a.title}</Link>
                  <p className="text-xs text-text-muted">{a.employer} · {a.destination_domain} · updated {relativeTime(a.updated_at)}</p></div>
                <StatusBadge status={a.state} />
              </li>))}</ul>
          ) : <EmptyState title="Nothing to review">Prepare an application from Remote Jobs.</EmptyState>}
        </Card>
      </div>
    </>
  );
}
