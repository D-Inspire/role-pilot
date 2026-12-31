"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { PostPhoto } from "@/components/studio/PostPhoto";
import { Badge, FlagList, RiskBadge, StatusBadge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, PageHeader } from "@/components/ui/Card";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { Notice, Skeleton } from "@/components/ui/Feedback";
import { Checkbox, Input, Select, Textarea } from "@/components/ui/Field";
import { AI_TIMEOUT, api, errorDetails, errorMessage, postIdempotent } from "@/lib/api/client";
import { useApi } from "@/lib/api/hooks";
import type { Account, DraftDetail } from "@/lib/api/types";
import { formatDate } from "@/lib/format";

type Check = { check: string; status: string; detail: string };

export default function DraftPage() {
  const { id } = useParams<{ id: string }>();
  const { data: d, mutate } = useApi<DraftDetail>(`/drafts/${id}`);
  const { data: integrations } = useApi<{ accounts: Account[] }>("/integrations");
  const [hook, setHook] = useState("");
  const [content, setContent] = useState("");
  const [ack, setAck] = useState(false);
  const [account, setAccount] = useState("");
  const [when, setWhen] = useState("");
  const [feedback, setFeedback] = useState("");
  const [hooks, setHooks] = useState<string[]>([]);
  const [msg, setMsg] = useState<{ tone: "success" | "danger" | "warning"; text: string } | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [confirmReject, setConfirmReject] = useState(false);

  useEffect(() => { if (d) { setHook(d.hook); setContent(d.content); } }, [d?.revision_number]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!d) return <Skeleton lines={10} />;
  const accounts = (integrations?.accounts ?? []).filter((a) => a.platform === d.platform && a.status === "enabled");
  const checks = d.verification_results as Check[];
  const dirty = hook !== d.hook || content !== d.content;
  const count = d.character_count as { total: number; limit: number; parts: number } | undefined;

  const run = async (label: string, fn: () => Promise<unknown>, ok?: string) => {
    setBusy(label);
    setMsg(null);
    try { await fn(); await mutate(); if (ok) setMsg({ tone: "success", text: ok }); }
    catch (e) {
      const details = errorDetails(e);
      const flags = (details?.flags as string[] | undefined)?.join(", ");
      setMsg({ tone: "danger", text: errorMessage(e) + (flags ? ` (${flags})` : "") });
    } finally { setBusy(null); }
  };

  return (
    <>
      <PageHeader title="Draft" description={`${d.platform} · ${d.category} · revision ${d.revision_number}`}
        actions={<><RiskBadge level={d.risk_level} /><StatusBadge status={d.status} /></>} />
      {msg && <div className="mb-4"><Notice tone={msg.tone}>{msg.text}</Notice></div>}
      <div className="grid gap-4 lg:grid-cols-[1fr_340px]">
        <div className="space-y-4">
          <Card title="Topic & angle"><p className="text-sm">{d.angle}</p></Card>
          <Card title="Hook & body" actions={count && (
            <span className={`text-sm ${count.total > count.limit && count.parts === 1 ? "text-danger-text" : "text-text-muted"}`}>
              {count.total} / {count.limit} chars{count.parts > 1 ? ` · ${count.parts} posts` : ""}</span>)}>
            <div className="space-y-3">
              <Input label="Hook" value={hook} onChange={(e) => setHook(e.target.value)} />
              {hooks.length > 0 && (
                <div className="flex flex-wrap gap-2">{hooks.map((h) => (
                  <button key={h} onClick={() => setHook(h)} className="rounded-full border border-border px-3 py-1 text-xs hover:bg-surface-muted">{h}</button>))}
                </div>)}
              <Textarea label="Body" value={content} onChange={(e) => setContent(e.target.value)} rows={14} className="font-[inherit]" />
              {d.thread_parts.length > 0 && (
                <details><summary className="cursor-pointer text-sm text-primary">Thread preview ({d.thread_parts.length})</summary>
                  <ol className="mt-2 space-y-2">{(d.thread_parts as string[]).map((p, i) => (
                    <li key={i} className="prose-draft rounded border border-border p-2 text-sm">{p}</li>))}</ol></details>)}
              <div className="flex flex-wrap gap-2">
                <Button disabled={!dirty} loading={busy === "save"} onClick={() => run("save",
                  () => api.patch(`/drafts/${id}`, { hook, content }), "Saved as a new revision. Any previous approval was invalidated.")}>Save edits</Button>
                <Button variant="quiet" onClick={async () => setHooks((await api.get<{ hooks: string[] }>(`/drafts/${id}/hooks`)).data.hooks)}>Hook ideas</Button>
              </div>
            </div>
          </Card>
          <PostPhoto draftId={id} image={d.image} editable={!["published", "publishing"].includes(d.status)}
            onChanged={async (text) => { await mutate(); setMsg({ tone: "success", text }); }} />
          <Card title="Checks">
            <FlagList flags={d.risk_flags as string[]} />
            <ul className="mt-3 space-y-1 text-sm">
              {checks.map((c) => (
                <li key={c.check} className="flex gap-2">
                  <Badge tone={c.status === "pass" ? "success" : c.status === "warn" ? "warning" : c.status === "fail" ? "danger" : "neutral"}
                    icon={c.status === "pass" ? "check" : c.status === "info" ? "dot" : "alert"}>{c.check.replace(/_/g, " ")}</Badge>
                  <span className="text-text-muted">{c.detail}</span>
                </li>
              ))}
            </ul>
          </Card>
          <Card title="Sources">
            <ul className="space-y-1 text-sm">
              {(d.source_references as { url: string; title: string; publisher?: string; published_at?: string | null }[]).map((s, i) => (
                <li key={s.url}>[{i + 1}] <a href={s.url} target="_blank" rel="noopener noreferrer">{s.title}</a>
                  <span className="text-xs text-text-muted"> · {s.publisher} · published {s.published_at ? formatDate(s.published_at) : "unknown"}</span></li>
              ))}
            </ul>
            {(d.personal_references as unknown[]).length > 0 && (
              <p className="mt-2 text-xs text-text-muted">Uses {(d.personal_references as unknown[]).length} reference(s) from your approved knowledge.</p>)}
          </Card>
          <Card title="Revision history">
            <ul className="space-y-1 text-sm">{(d.revisions ?? []).map((r) => (
              <li key={r.revision_number}>rev {r.revision_number} · {r.change_source} · {formatDate(r.created_at)}
                {r.change_note && ` — ${r.change_note}`}</li>))}</ul>
          </Card>
        </div>
        <div className="space-y-4">
          <Card title="Approval">
            <p className="text-sm text-text-muted">Requirement: <strong>{d.approval_requirement === "manual_required" ? "Your approval" : "Eligible for auto-publish policy"}</strong></p>
            <p className="mt-1 text-sm">Valid approval: {d.valid_approval_id ? "yes (this revision)" : "none"}</p>
            {["draft", "needs_review", "failed"].includes(d.status) && (
              <div className="mt-3 space-y-3">
                {d.risk_level !== "low" && <Checkbox label="I reviewed the risk flags and sources" checked={ack} onChange={(e) => setAck(e.target.checked)} />}
                <Button className="w-full" loading={busy === "approve"} disabled={dirty}
                  onClick={() => run("approve", () => postIdempotent(`/drafts/${id}/approve`, { revision: d.revision_number,
                    acknowledge_risks: ack, connected_account_id: account || null }), "Approved this revision.")}>
                  Approve revision {d.revision_number}</Button>
                <Button className="w-full" variant="danger" onClick={() => setConfirmReject(true)}>Reject</Button>
              </div>
            )}
          </Card>
          <Card title="Schedule">
            {accounts.length === 0 ? <p className="text-sm text-text-muted">Connect a {d.platform} account, or use manual copy below.</p> : (
              <div className="space-y-3">
                <Select label="Destination" value={account} onChange={(e) => setAccount(e.target.value)}
                  options={[{ value: "", label: "Choose account" }, ...accounts.map((a) => ({ value: a.id, label: `${a.display_name}${a.is_sandbox ? " (sandbox)" : ""}` }))]} />
                <Input label="When (leave empty to publish now)" type="datetime-local" value={when} onChange={(e) => setWhen(e.target.value)} />
                <Button className="w-full" disabled={!account || !["approved", "scheduled", "failed"].includes(d.status)} loading={busy === "schedule"}
                  onClick={() => run("schedule", async () => {
                    const r = await postIdempotent<{ warnings: string[] }>(`/drafts/${id}/schedule`, { connected_account_id: account,
                      scheduled_at: when ? new Date(when).toISOString() : null });
                    if (r.warnings.length) setMsg({ tone: "warning", text: r.warnings.join(" ") });
                  })}>{when ? "Schedule" : "Publish now"}</Button>
                {d.status === "scheduled" && <Button className="w-full" variant="secondary"
                  onClick={() => run("cancel", () => api.post(`/drafts/${id}/cancel`, { scope: "schedule" }), "Schedule cancelled.")}>Cancel schedule</Button>}
              </div>
            )}
            <div className="mt-4 border-t border-border pt-3">
              <Button variant="quiet" className="w-full" onClick={async () => {
                const r = await api.get<{ text: string; image: { page_url: string } | null }>(`/drafts/${id}/manual-copy`);
                await navigator.clipboard.writeText(r.data.text);
                setMsg({ tone: "success", text: r.data.image
                  ? "Copied (photo credit included). Download the photo from its photo page and add it to the post. After posting, mark it as published from Published Posts."
                  : "Copied. After posting manually, mark it as published from Published Posts." });
              }}>Copy for manual posting</Button>
            </div>
          </Card>
          <Card title="Improve">
            <Textarea label="Feedback for regeneration" value={feedback} onChange={(e) => setFeedback(e.target.value)} rows={3}
              hint="e.g. make it more concise, more practical" />
            <div className="mt-3 flex flex-wrap gap-2">
              <Button variant="secondary" loading={busy === "regen"} onClick={() => run("regen",
                () => api.post(`/drafts/${id}/regenerate`, { feedback: feedback || null }, AI_TIMEOUT), "Regenerated as a new revision.")}>Regenerate</Button>
              {[5, 3, 1].map((r) => <Button key={r} size="sm" variant="quiet" onClick={() => run("fb",
                () => api.post(`/drafts/${id}/feedback`, { rating: r }), "Thanks — feedback recorded.")}>{r === 5 ? "Great" : r === 3 ? "OK" : "Poor"}</Button>)}
            </div>
          </Card>
          <Card title="Publishing history">
            {(d.jobs ?? []).length === 0 ? <p className="text-sm text-text-muted">Not scheduled yet.</p> : (
              <ul className="space-y-2 text-sm">{(d.jobs ?? []).map((j) => (
                <li key={j.id}><StatusBadge status={j.status} /> {j.platform} · {formatDate(j.scheduled_at ?? j.created_at)}
                  {j.external_url && <> · <a href={j.external_url} target="_blank" rel="noopener noreferrer">view</a></>}
                  {j.last_error_message && <p className="text-xs text-text-muted">{j.last_error_message}</p>}</li>))}</ul>)}
          </Card>
        </div>
      </div>
      <ConfirmDialog open={confirmReject} title="Reject this draft?" confirmLabel="Reject" destructive
        onCancel={() => setConfirmReject(false)} onConfirm={() => { setConfirmReject(false);
          void run("reject", () => api.post(`/drafts/${id}/reject`, { reason: feedback || null }), "Draft rejected."); }}>
        <p>The draft moves to Rejected and any scheduled publication is cancelled. You can regenerate it later.</p>
      </ConfirmDialog>
    </>
  );
}
