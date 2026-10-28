"use client";

import Link from "next/link";
import { useMemo, useState } from "react";

import { StatusBadge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { PageHeader } from "@/components/ui/Card";
import { Skeleton } from "@/components/ui/Feedback";
import { useApi } from "@/lib/api/hooks";
import type { PublishingJob } from "@/lib/api/types";

const DAY = 86_400_000;

export default function CalendarPage() {
  const { data } = useApi<PublishingJob[]>("/publishing/jobs?limit=500");
  const [offset, setOffset] = useState(0);
  const start = useMemo(() => {
    const d = new Date();
    d.setHours(0, 0, 0, 0);
    d.setDate(d.getDate() - ((d.getDay() + 6) % 7) + offset * 7);
    return d;
  }, [offset]);
  const days = Array.from({ length: 7 }, (_, i) => new Date(start.getTime() + i * DAY));
  if (!data) return <Skeleton lines={6} />;
  const at = (j: PublishingJob) => new Date(j.published_at ?? j.scheduled_at ?? j.created_at);

  return (
    <>
      <PageHeader title="Content Calendar" description="Scheduled and published posts by day, in your local time."
        actions={<>
          <Button variant="secondary" size="sm" onClick={() => setOffset(offset - 1)}>Previous week</Button>
          <Button variant="secondary" size="sm" onClick={() => setOffset(0)}>This week</Button>
          <Button variant="secondary" size="sm" onClick={() => setOffset(offset + 1)}>Next week</Button></>} />
      <div className="grid gap-3 md:grid-cols-7">
        {days.map((day) => {
          const items = data.filter((j) => at(j).toDateString() === day.toDateString());
          return (
            <section key={day.toISOString()} className="min-h-32 rounded-md border border-border bg-surface p-3"
              aria-label={day.toDateString()}>
              <h2 className="text-sm font-semibold">{day.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" })}</h2>
              <ul className="mt-2 space-y-2">
                {items.map((j) => (
                  <li key={j.id} className="text-xs">
                    <Link href={`/studio/${j.draft_id}`}>{at(j).toLocaleTimeString(undefined, { timeStyle: "short" })} · {j.platform}</Link>
                    <div className="mt-1"><StatusBadge status={j.status} /></div>
                  </li>
                ))}
              </ul>
            </section>
          );
        })}
      </div>
    </>
  );
}
