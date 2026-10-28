"use client";

import Link from "next/link";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { PageHeader } from "@/components/ui/Card";
import { EmptyState, Skeleton } from "@/components/ui/Feedback";
import { api } from "@/lib/api/client";
import { useApi } from "@/lib/api/hooks";
import type { Notification } from "@/lib/api/types";
import { relativeTime } from "@/lib/format";

const ITEM_TONE = { new: "info", updated: "accent", expired: "neutral", unverified: "warning", seen: "neutral" } as const;

export default function NotificationsPage() {
  const { data, mutate } = useApi<Notification[]>("/notifications?limit=100");
  if (!data) return <Skeleton />;
  return (
    <>
      <PageHeader title="Notifications" actions={<Button variant="secondary" size="sm"
        onClick={async () => { await api.post("/notifications/read-all"); await mutate(); }}>Mark all read</Button>} />
      {data.length === 0 ? <EmptyState title="No notifications" /> : (
        <ul className="divide-y divide-border rounded-md border border-border bg-surface">
          {data.map((n) => (
            <li key={n.id} className={`flex flex-wrap items-start justify-between gap-2 p-3 ${n.read_at ? "" : "bg-primary-soft/40"}`}>
              <div>
                <p className="font-medium">{n.deep_link ? <Link href={n.deep_link} onClick={() => api.post(`/notifications/${n.id}/read`)}>{n.title}</Link> : n.title}</p>
                {n.body && <p className="text-sm text-text-muted">{n.body}</p>}
                <p className="text-xs text-text-muted">{relativeTime(n.created_at)}</p>
              </div>
              <Badge tone={ITEM_TONE[n.item_status as keyof typeof ITEM_TONE] ?? "neutral"}>{n.item_status}</Badge>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
