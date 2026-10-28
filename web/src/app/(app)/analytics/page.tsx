"use client";

import { TrendChart } from "@/components/charts/TrendChart";
import { Card, PageHeader, Stat } from "@/components/ui/Card";
import { Notice, Skeleton } from "@/components/ui/Feedback";
import { useApi } from "@/lib/api/hooks";
import { pct } from "@/lib/format";

type Row = { key: string; n: number; median_engagement: number; relative_to_baseline: number | null; reliable: boolean };
type Overview = {
  drafts: { total: number; edited: number; edit_rate: number; by_status: Record<string, number> };
  approvals: { approved: number; auto_approved: number; rejected: number; acceptance_rate: number };
  publishing: { published: number; by_status: Record<string, number> };
  performance: { baseline_median_engagement: number | null; posts_with_metrics: number; note: string;
    comparisons: Record<string, Row[]> };
  over_time: { week: string; published: number; engagement: number }[];
  feedback: { count: number; average_rating: number | null };
  recommendations: { type: string; message: string; confidence: string }[];
  costs: { month_to_date_usd: number; monthly_budget_usd: number; budget_used_pct: number | null; provider: string;
    note: string };
};

export default function AnalyticsPage() {
  const { data } = useApi<Overview>("/analytics/overview");
  if (!data) return <Skeleton lines={8} />;
  return (
    <>
      <PageHeader title="Analytics" description="How your content performs relative to your own history — not universal benchmarks." />
      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Drafts created" value={data.drafts.total} hint={`${pct(data.drafts.edit_rate)} edited before use`} />
        <Stat label="Acceptance rate" value={pct(data.approvals.acceptance_rate)} hint={`${data.approvals.rejected} rejected`} />
        <Stat label="Published" value={data.publishing.published} />
        <Stat label="Average rating" value={data.feedback.average_rating ?? "—"} hint={`${data.feedback.count} ratings`} />
      </div>
      <div className="space-y-4">
        <Card title="Over time">
          {data.over_time.length ? <TrendChart labels={data.over_time.map((w) => w.week)} published={data.over_time.map((w) => w.published)}
            engagement={data.over_time.map((w) => w.engagement)} /> : <p className="text-sm text-text-muted">No published posts yet.</p>}
        </Card>
        <Card title="Performance by group">
          <Notice>{data.performance.note}</Notice>
          {Object.entries(data.performance.comparisons).map(([group, rows]) => rows.length > 0 && (
            <div key={group} className="mt-4 overflow-x-auto" tabIndex={0} role="region" aria-label={`Performance by ${group}`}>
              <h3 className="mb-1 text-sm font-semibold capitalize">{group}</h3>
              <table className="w-full min-w-[420px] text-sm">
                <thead className="text-left text-text-muted"><tr><th>Group</th><th>Posts</th><th>Median engagement</th><th>vs. your median</th><th>Reliable?</th></tr></thead>
                <tbody>{rows.map((r) => (
                  <tr key={r.key} className="border-t border-border"><td className="py-1">{r.key}</td><td>{r.n}</td><td>{r.median_engagement}</td>
                    <td>{r.relative_to_baseline ?? "—"}×</td><td>{r.reliable ? "Yes" : "Too few posts"}</td></tr>))}</tbody>
              </table>
            </div>
          ))}
        </Card>
        <Card title="Recommendations">
          <ul className="space-y-2 text-sm">{data.recommendations.map((r, i) => <li key={i}>• {r.message}
            <span className="text-xs text-text-muted"> ({r.confidence})</span></li>)}</ul>
          <p className="mt-3 text-xs text-text-muted">Recommendations adjust topic ranking and defaults only. They never change your publishing rules.</p>
        </Card>
        <Card title="AI cost this month">
          <p className="text-sm">${data.costs.month_to_date_usd.toFixed(2)} of ${data.costs.monthly_budget_usd.toFixed(2)} budget
            {data.costs.budget_used_pct !== null && ` (${data.costs.budget_used_pct}%)`} · provider: {data.costs.provider}</p>
          <p className="mt-1 text-xs text-text-muted">{data.costs.note}</p>
        </Card>
      </div>
    </>
  );
}
