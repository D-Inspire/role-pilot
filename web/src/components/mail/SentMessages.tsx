"use client";

import Link from "next/link";
import { useState } from "react";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { EmptyState, Notice, Skeleton } from "@/components/ui/Feedback";
import { api, errorMessage } from "@/lib/api/client";
import { useApi } from "@/lib/api/hooks";
import type { SentEmail, SentEmailDetail } from "@/lib/api/types";
import { formatDate } from "@/lib/format";

const STATUS: Record<string, { label: string; tone: "success" | "warning" | "danger" | "info" }> = {
  sent: { label: "Sent", tone: "success" }, sending: { label: "Sending", tone: "info" },
  unclear: { label: "Check Sent folder", tone: "warning" }, failed: { label: "Not sent", tone: "danger" },
};

function Row({ m, onDeleted }: { m: SentEmail; onDeleted: () => void }) {
  const [open, setOpen] = useState(false);
  const { data: detail } = useApi<SentEmailDetail>(open ? `/sent-emails/${m.id}` : null);
  const [confirm, setConfirm] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const status = STATUS[m.status] ?? { label: m.status, tone: "info" as const };
  const download = async () => {
    setBusy("dl"); setError(null);
    try { window.location.assign((await api.post<{ url: string }>(`/sent-emails/${m.id}/attachment-link`)).data.url); }
    catch (e) { setError(errorMessage(e)); } finally { setBusy(null); }
  };
  return (
    <li className="py-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="font-medium">{m.subject}</p>
          <p className="text-xs text-text-muted">{m.employer ?? "Application"}{m.role ? ` · ${m.role}` : ""} · {formatDate(m.sent_at ?? m.created_at)}</p>
          <p className="break-all text-xs text-text-muted">From {m.from_address} → To {m.to_address}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {m.origin === "pasted_link" && <Badge tone="neutral">From a link</Badge>}
          <Badge tone={status.tone}>{status.label}</Badge>
        </div>
      </div>
      {m.error && m.status !== "sent" && <p className="mt-1 text-xs text-text-muted">{m.error}</p>}
      <div className="mt-2 flex flex-wrap gap-2">
        <Button size="sm" variant="quiet" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? "Hide email" : "Show email"}</Button>
        {m.attachment_size > 0 && <Button size="sm" variant="secondary" loading={busy === "dl"} onClick={download}>
          Download {m.attachment_name}</Button>}
        {m.application_id && <Link href={`/applications/${m.application_id}`} className="inline-flex min-h-9 items-center px-3 text-sm">Application</Link>}
        {m.status !== "sending" && <Button size="sm" variant="quiet" onClick={() => setConfirm(true)}>Delete copy</Button>}
      </div>
      {open && (detail
        ? <pre className="prose-draft mt-2 max-h-80 overflow-auto whitespace-pre-wrap rounded border border-border bg-surface-muted p-3 text-sm">{detail.body}</pre>
        : <Skeleton lines={3} />)}
      {error && <div className="mt-2"><Notice tone="danger">{error}</Notice></div>}
      <ConfirmDialog open={confirm} title="Delete RolePilot's copy?" confirmLabel="Delete copy" destructive busy={busy === "del"}
        onCancel={() => setConfirm(false)} onConfirm={async () => {
          setBusy("del");
          try { await api.delete(`/sent-emails/${m.id}`); setConfirm(false); onDeleted(); }
          catch (e) { setError(errorMessage(e)); setConfirm(false); } finally { setBusy(null); }
        }}>
        <p>The email stays in your mailbox&apos;s Sent folder and the application is unchanged. Only RolePilot&apos;s copy is removed.</p>
      </ConfirmDialog>
    </li>
  );
}

/** Sent messages (MAIL-017/018): every application email RolePilot sent for you, exactly as it went out. */
export function SentMessages({ applicationId }: { applicationId?: string | null }) {
  const { data, mutate } = useApi<SentEmail[]>(`/sent-emails${applicationId ? `?application_id=${applicationId}` : ""}`);
  if (!data) return <Skeleton lines={6} />;
  if (data.length === 0) {
    return <EmptyState title="No application emails yet">When you send an application by email, the exact message and
      the CV that was attached appear here.</EmptyState>;
  }
  return <ul className="divide-y divide-border rounded-md border border-border bg-surface px-4">
    {data.map((m) => <Row key={m.id} m={m} onDeleted={() => void mutate()} />)}</ul>;
}
