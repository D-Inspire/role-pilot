"use client";

import { useState } from "react";

import { Badge, StatusBadge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, PageHeader, Stat } from "@/components/ui/Card";
import { ErrorState, Notice, Skeleton } from "@/components/ui/Feedback";
import { api, errorMessage } from "@/lib/api/client";
import { useApi } from "@/lib/api/hooks";
import { formatDate, relativeTime } from "@/lib/format";

type Status = { status: string; detail: string };
type AIRow = Status & { key: string; name: string; role: string; model: string | null; configured: boolean;
  calls_24h: number; failures_24h: number; avg_latency_ms: number | null; last_used_at: string | null };
type ResearchRow = Status & { key: string; name: string; active: boolean; needs_key: boolean; sample_data: boolean };
type SocialRow = Status & { key: string; name: string; accounts: { display_name: string; sandbox: boolean }[] };
type JobRow = { key: string; name: string; status: string; terms_review: string; last_success_at: string | null;
  last_error: string | null };
type SimpleRow = Status & { key: string; name: string };
type Snapshot = {
  generated_at: string;
  last_checked_at: string | null;
  mode: { environment: string; integrations: string };
  ai: { configured_main: string; first_ready: string; last_answered_by: string | null; last_answered_at: string | null;
    calls_24h: number; failures_24h: number; providers: AIRow[] };
  research: ResearchRow[];
  social: SocialRow[];
  jobs: JobRow[];
  notifications: SimpleRow[];
  infrastructure: SimpleRow[];
};
type Activity = { items: { at: string; kind: "ai" | "event"; service: string; action: string; status: string | null;
  detail: string; actor?: string }[] };

const FILTERS = [{ key: "all", label: "Everything" }, { key: "ai", label: "AI calls" }, { key: "events", label: "Events" }] as const;

/** Wide tables scroll sideways on phones; focusable so keyboard users can scroll them too. */
function Table({ label, head, children }: { label: string; head: string[]; children: React.ReactNode }) {
  return (
    <div className="overflow-x-auto" tabIndex={0} role="region" aria-label={label}>
      <table className="w-full min-w-[640px] text-sm">
        <thead className="text-left text-text-muted">
          <tr>{head.map((h) => <th key={h} scope="col" className="pb-2 pr-3 font-medium">{h}</th>)}</tr>
        </thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  );
}

const td = "py-2 pr-3 align-top";

export default function ServicesPage() {
  const { data, error, mutate } = useApi<Snapshot>("/system/services", { refreshInterval: 60_000 });
  const [filter, setFilter] = useState<(typeof FILTERS)[number]["key"]>("all");
  const { data: log } = useApi<Activity>(`/system/activity?kind=${filter}&limit=50`, { refreshInterval: 30_000 });
  const [checking, setChecking] = useState(false);
  const [checkError, setCheckError] = useState<string | null>(null);

  const runCheck = async () => {
    setChecking(true);
    setCheckError(null);
    try {
      await mutate((await api.post<Snapshot>("/system/services/check")).data, { revalidate: false });
    } catch (err) {
      setCheckError(errorMessage(err, "The health check could not run. Please try again."));
    } finally {
      setChecking(false);
    }
  };

  if (error) return <ErrorState error={error} retry={() => mutate()} />;
  if (!data) return <Skeleton lines={10} />;

  const all = [...data.ai.providers, ...data.research, ...data.social, ...data.jobs, ...data.notifications,
    ...data.infrastructure];
  const attention = all.filter((s) => s.status === "failing" || s.status === "revoked" || s.status === "expired").length;
  const answering = data.ai.last_answered_by ?? data.ai.first_ready;

  return (
    <>
      <PageHeader title="API & Services"
        description="Every outside service RolePilot uses, whether it is working, which AI is answering, and what happened recently. Keys are never shown here."
        actions={<Button onClick={runCheck} loading={checking}>Run health check</Button>} />

      <p className="-mt-3 mb-4 text-sm text-text-muted" aria-live="polite">
        {data.last_checked_at ? `Last health check ${relativeTime(data.last_checked_at)}.` : "No health check run yet."}
        {" "}The check uses free, read-only requests and does not use up your AI quota.
        {data.mode.integrations === "sandbox" && " Social platforms are in simulator mode."}
      </p>
      {checkError && <div className="mb-4"><Notice tone="danger">{checkError}</Notice></div>}

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="AI answering now" value={answering}
          hint={data.ai.last_answered_at ? `Last answer ${relativeTime(data.ai.last_answered_at)}` : "No AI calls in the last 24 hours"} />
        <Stat label="Main AI (first choice)" value={data.ai.configured_main} />
        <Stat label="AI calls, last 24 hours" value={data.ai.calls_24h}
          hint={`${data.ai.failures_24h} failed and moved to a backup`} />
        <Stat label="Services needing attention" value={attention} hint={attention ? "See the red badges below" : "All clear"} />
      </div>

      <div className="space-y-4">
        <Card title="AI providers">
          <p className="mb-3 text-sm text-text-muted">Tried from top to bottom. When one fails or runs out of free quota, the next one answers automatically.</p>
          <Table label="AI providers" head={["Order", "Provider", "Status", "Details", "Calls (24h)", "Avg. speed", "Last used"]}>
            {data.ai.providers.map((p) => (
              <tr key={p.key} className="border-t border-border">
                <td className={`${td} capitalize text-text-muted`}>{p.role}</td>
                <td className={td}>
                  <span className="font-medium">{p.name}</span>
                  {p.name === answering && <> <Badge tone="info" icon="check">Answering now</Badge></>}
                  {p.model && <div className="text-xs text-text-muted">{p.model}</div>}
                </td>
                <td className={td}><StatusBadge status={p.status} /></td>
                <td className={td}>{p.detail}</td>
                <td className={td}>{p.calls_24h}{p.failures_24h > 0 && <span className="text-text-muted"> ({p.failures_24h} failed)</span>}</td>
                <td className={td}>{p.avg_latency_ms !== null ? `${(p.avg_latency_ms / 1000).toFixed(1)} s` : "—"}</td>
                <td className={td}>{p.last_used_at ? relativeTime(p.last_used_at) : "—"}</td>
              </tr>
            ))}
          </Table>
        </Card>

        <Card title="Research sources">
          <Table label="Research sources" head={["Source", "Status", "Details", "Needs a key"]}>
            {data.research.map((r) => (
              <tr key={r.key} className="border-t border-border">
                <td className={td}><span className="font-medium">{r.name}</span>
                  {r.sample_data && r.active && <> <Badge tone="warning" icon="alert">Sample data</Badge></>}</td>
                <td className={td}><StatusBadge status={r.status} /></td>
                <td className={td}>{r.detail}</td>
                <td className={td}>{r.needs_key ? "Yes" : "No"}</td>
              </tr>
            ))}
          </Table>
        </Card>

        <Card title="Social publishing">
          <Table label="Social publishing" head={["Platform", "Status", "Details", "Accounts"]}>
            {data.social.map((s) => (
              <tr key={s.key} className="border-t border-border">
                <td className={`${td} font-medium`}>{s.name}</td>
                <td className={td}><StatusBadge status={s.status} /></td>
                <td className={td}>{s.detail}</td>
                <td className={td}>{s.accounts.length
                  ? s.accounts.map((a) => `${a.display_name}${a.sandbox ? " (simulator)" : ""}`).join(", ") : "—"}</td>
              </tr>
            ))}
          </Table>
        </Card>

        <Card title="Job sources">
          {data.jobs.length === 0 ? <p className="text-sm text-text-muted">No job sources registered yet.</p> : (
            <Table label="Job sources" head={["Source", "Status", "Terms review", "Last success", "Last error"]}>
              {data.jobs.map((j) => (
                <tr key={j.key} className="border-t border-border">
                  <td className={`${td} font-medium`}>{j.name}</td>
                  <td className={td}><StatusBadge status={j.status} /></td>
                  <td className={`${td} capitalize`}>{j.terms_review.replace(/_/g, " ")}</td>
                  <td className={td}>{j.last_success_at ? relativeTime(j.last_success_at) : "—"}</td>
                  <td className={td}>{j.last_error ?? "—"}</td>
                </tr>
              ))}
            </Table>
          )}
        </Card>

        <div className="grid gap-4 lg:grid-cols-2">
          {([["Notifications", data.notifications], ["App infrastructure", data.infrastructure]] as const).map(([title, rows]) => (
            <Card key={title} title={title}>
              <ul className="space-y-3 text-sm">
                {rows.map((r) => (
                  <li key={r.key} className="flex flex-wrap items-start justify-between gap-2">
                    <div><p className="font-medium">{r.name}</p><p className="text-text-muted">{r.detail}</p></div>
                    <StatusBadge status={r.status} />
                  </li>
                ))}
              </ul>
            </Card>
          ))}
        </div>

        <Card title="Activity log" actions={
          <div role="group" aria-label="Filter activity" className="flex gap-1">
            {FILTERS.map((f) => (
              <Button key={f.key} size="sm" variant={filter === f.key ? "secondary" : "quiet"}
                aria-pressed={filter === f.key} onClick={() => setFilter(f.key)}>{f.label}</Button>
            ))}
          </div>}>
          {!log ? <Skeleton lines={4} /> : log.items.length === 0 ? (
            <p className="text-sm text-text-muted">Nothing recorded yet.</p>
          ) : (
            <Table label="Activity log" head={["When", "Type", "Service", "What happened", "Result", "Details"]}>
              {log.items.map((i, n) => (
                <tr key={`${i.at}-${n}`} className="border-t border-border">
                  <td className={`${td} whitespace-nowrap`} title={formatDate(i.at)}>{relativeTime(i.at)}</td>
                  <td className={td}>{i.kind === "ai" ? "AI call" : "Event"}</td>
                  <td className={`${td} capitalize`}>{i.service}</td>
                  <td className={`${td} capitalize`}>{i.action}</td>
                  <td className={td}>{i.status ? <StatusBadge status={i.status} /> : "—"}</td>
                  <td className={`${td} text-text-muted`}>{i.detail}</td>
                </tr>
              ))}
            </Table>
          )}
        </Card>
      </div>
    </>
  );
}
