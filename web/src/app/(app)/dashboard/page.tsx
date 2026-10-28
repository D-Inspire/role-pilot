"use client";

import Link from "next/link";

import { EmergencyPause } from "@/components/shell/EmergencyPause";
import { Badge, ScorePill, StatusBadge } from "@/components/ui/Badge";
import { Card, PageHeader, Stat } from "@/components/ui/Card";
import { EmptyState, ErrorState, Notice, Skeleton } from "@/components/ui/Feedback";
import { useApi } from "@/lib/api/hooks";
import type { Dashboard } from "@/lib/api/types";
import { formatDate, relativeTime } from "@/lib/format";

export default function DashboardPage() {
  const { data, error, mutate } = useApi<Dashboard>("/dashboard", { refreshInterval: 60_000 });
  if (error) return <ErrorState error={error} retry={() => mutate()} />;
  if (!data) return <Skeleton lines={8} />;
  const a = data.automation;
  const onboardingDone = Boolean(data.onboarding.completed);

  return (
    <>
      <PageHeader title="Dashboard" description="What needs your attention across posts and job applications."
        actions={<EmergencyPause />} />
      {!onboardingDone && (
        <div className="mb-6"><Notice title="Finish setting up">
          Import your conversation exports and approve your profile to get personalised topics.{" "}
          <Link href="/onboarding">Continue onboarding</Link>
        </Notice></div>
      )}
      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Drafts awaiting approval" value={data.drafts_awaiting_approval} />
        <Stat label="New topic ideas" value={data.new_topics} />
        <Stat label="New job matches" value={data.jobs.new_matches} />
        <Stat label="Applications to review" value={data.jobs.applications_awaiting_review} />
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Automation status">
          <ul className="space-y-2 text-sm">
            <li className="flex items-center justify-between">Automatic publishing
              <Badge tone={a.auto_publish_enabled ? "info" : "neutral"} icon={a.auto_publish_enabled ? "check" : "dot"}>
                {a.auto_publish_enabled ? `On (${a.mode})` : "Off"}</Badge></li>
            <li className="flex items-center justify-between">Publishing
              <StatusBadge status={a.publishing_paused ? "paused" : "healthy"} /></li>
            <li className="flex items-center justify-between">Job submissions
              <StatusBadge status={data.jobs_controls.submissions_paused ? "paused" : "healthy"} /></li>
            <li className="flex items-center justify-between">Job discovery
              <StatusBadge status={data.jobs_controls.discovery_paused ? "paused" : "healthy"} /></li>
          </ul>
        </Card>
        <Card title="Upcoming posts" actions={<Link href="/calendar">Calendar</Link>}>
          {data.upcoming_posts.length ? (
            <ul className="divide-y divide-border">
              {data.upcoming_posts.map((p) => (
                <li key={p.id} className="flex items-center justify-between gap-2 py-2 text-sm">
                  <Link href={`/studio/${p.id}`} className="truncate">{p.hook || "Untitled"}</Link>
                  <span className="shrink-0 text-text-muted">{p.platform} · {formatDate(p.scheduled_at)}</span>
                </li>
              ))}
            </ul>
          ) : <EmptyState title="Nothing scheduled">Approve a draft and pick a time to schedule it.</EmptyState>}
        </Card>
        <Card title="Publishing issues">
          {data.publishing_failures.length ? (
            <ul className="space-y-2">
              {data.publishing_failures.map((f) => (
                <li key={f.id} className="flex items-start justify-between gap-2 text-sm">
                  <div><StatusBadge status={f.status} /> <span className="ml-1">{f.platform}</span>
                    {f.error && <p className="mt-1 text-text-muted">{f.error}</p>}</div>
                  <Link href={`/published?job=${f.id}`}>Review</Link>
                </li>
              ))}
            </ul>
          ) : <p className="text-sm text-text-muted">No recent failures.</p>}
        </Card>
        <Card title="Connected accounts" actions={<Link href="/accounts">Manage</Link>}>
          {data.accounts.length ? (
            <ul className="space-y-2 text-sm">
              {data.accounts.map((acc) => (
                <li key={acc.id} className="flex items-center justify-between">
                  <span>{acc.platform} · {acc.display_name}{acc.sandbox && " (sandbox)"}</span>
                  <StatusBadge status={acc.status === "enabled" ? acc.authorization_status : acc.status} />
                </li>
              ))}
            </ul>
          ) : <p className="text-sm text-text-muted">No accounts connected yet.</p>}
        </Card>
        <Card title="Top job matches" actions={<Link href="/jobs">Remote Jobs</Link>}>
          {data.jobs.top_matches.length ? (
            <ul className="divide-y divide-border">
              {data.jobs.top_matches.map((j) => (
                <li key={j.id} className="flex items-center justify-between gap-2 py-2 text-sm">
                  <Link href={`/jobs/${j.id}`} className="truncate">{j.ref} · {j.title} — {j.employer}</Link>
                  <ScorePill score={j.score} />
                </li>
              ))}
            </ul>
          ) : <p className="text-sm text-text-muted">Run a search from Remote Jobs to see matches.</p>}
        </Card>
        <Card title="Job search">
          <ul className="space-y-2 text-sm">
            <li>Last search: {data.jobs.last_search.at ? relativeTime(data.jobs.last_search.at) : "never"}
              {data.jobs.last_search.status && <span className="ml-2"><StatusBadge status={data.jobs.last_search.status} /></span>}</li>
            <li>Next scheduled: {data.jobs.next_searches.map((t) => formatDate(t)).join(" · ") || "paused"}</li>
            <li>Applications in progress: {data.jobs.applications_in_progress}</li>
            {data.jobs.deadlines.map((d) => (
              <li key={d.application_id}><Link href={`/applications/${d.application_id}`}>{d.ref}</Link> deadline{" "}
                {formatDate(d.deadline_at)}</li>
            ))}
          </ul>
          <div className="mt-3 flex flex-wrap gap-2">
            {data.jobs.source_health.map((s) => (
              <span key={s.provider_key} className="text-xs">{s.display_name}: <StatusBadge status={s.paused ? "paused" : s.health} /></span>
            ))}
          </div>
        </Card>
      </div>
    </>
  );
}
