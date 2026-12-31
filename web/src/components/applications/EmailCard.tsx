"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Notice } from "@/components/ui/Feedback";
import { Input } from "@/components/ui/Field";
import { api, errorMessage } from "@/lib/api/client";
import { useApi } from "@/lib/api/hooks";
import type { EmailPreview } from "@/lib/api/types";

/**
 * The application email (PRD v1.2 Phase 4): what will be sent from the user's own mailbox, an editable subject,
 * and — after sending — the outcome. Sending itself only happens from the final confirmation.
 */
export function EmailCard({ appId, state, mode, requiredAction, onChanged }: { appId: string; state: string;
  mode: string; requiredAction?: string | null; onChanged: () => void }) {
  const { data, mutate } = useApi<EmailPreview>(`/applications/${appId}/email-preview`);
  const [subject, setSubject] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { if (data?.email) setSubject(data.email.subject); }, [data?.email?.subject]); // eslint-disable-line react-hooks/exhaustive-deps

  const run = async (label: string, fn: () => Promise<unknown>) => {
    setBusy(label); setError(null);
    try { await fn(); await mutate(); onChanged(); } catch (e) { setError(errorMessage(e)); } finally { setBusy(null); }
  };

  if (mode === "email" && state === "outcome_unknown") {
    return (
      <Card title="Did the email go out?">
        <Notice tone="warning">{requiredAction ?? "Check your mailbox's Sent folder for this application email."}</Notice>
        <p className="mt-2 text-xs text-text-muted">RolePilot never resends on its own, so you can&apos;t end up emailing the employer twice.</p>
        <div className="mt-3 flex flex-wrap gap-2">
          <Button size="sm" loading={busy === "yes"} onClick={() => run("yes",
            () => api.post(`/applications/${appId}/email-outcome`, { sent: true }))}>It&apos;s in my Sent folder</Button>
          <Button size="sm" variant="secondary" loading={busy === "no"} onClick={() => run("no",
            () => api.post(`/applications/${appId}/email-outcome`, { sent: false }))}>It isn&apos;t there</Button>
        </div>
        {error && <div className="mt-2"><Notice tone="danger">{error}</Notice></div>}
      </Card>
    );
  }
  if (mode === "email" && ["submitted", "confirmed_for_submission", "submitting"].includes(state)) {
    return (
      <Card title="Application email">
        <p className="text-sm">{state === "submitted" ? "Sent from your mailbox. Replies will arrive in your inbox."
          : "Sending from your mailbox…"}</p>
        <p className="mt-2 text-sm"><Link href={`/applications/sent?application=${appId}`}>View the sent message</Link></p>
      </Card>
    );
  }
  if (!data) return null;
  if (!data.available || !data.email) {
    return (
      <Card title="Send by email">
        <p className="text-sm text-text-muted">{data.reason}</p>
        <p className="mt-2 text-xs text-text-muted">Until then, you&apos;ll submit on the official application page.
          {" "}<Link href="/settings/mailboxes">Mailboxes</Link></p>
      </Card>
    );
  }
  const e = data.email;
  const dirty = subject.trim() !== e.subject;
  return (
    <Card title="Email to send">
      <dl className="space-y-1 text-sm">
        <div><dt className="inline text-text-muted">From </dt><dd className="inline break-all font-medium">{e.from_address}</dd></div>
        <div><dt className="inline text-text-muted">To </dt><dd className="inline break-all font-medium">{e.to_address}</dd></div>
        <div><dt className="inline text-text-muted">Attached </dt><dd className="inline">{e.attachment_name}</dd></div>
      </dl>
      <form className="mt-3 space-y-2" onSubmit={(ev) => { ev.preventDefault(); void run("subject",
        () => api.patch(`/applications/${appId}/email`, { email_subject: subject })); }}>
        <Input label="Subject" value={subject} maxLength={200} onChange={(ev) => setSubject(ev.target.value)} />
        <div className="flex flex-wrap gap-2">
          <Button size="sm" type="submit" disabled={!dirty || !subject.trim()} loading={busy === "subject"}>Save subject</Button>
          {!e.subject_is_default && <Button size="sm" variant="quiet" type="button" loading={busy === "reset"}
            onClick={() => run("reset", () => api.patch(`/applications/${appId}/email`, { email_subject: null }))}>Use default</Button>}
        </div>
      </form>
      <details className="mt-3 text-sm">
        <summary className="cursor-pointer text-primary">Email text (your cover letter)</summary>
        <pre className="prose-draft mt-2 max-h-64 overflow-auto whitespace-pre-wrap rounded border border-border bg-surface-muted p-3 text-sm">{e.body}</pre>
      </details>
      {error && <div className="mt-2"><Notice tone="danger">{error}</Notice></div>}
      <p className="mt-3 text-xs text-text-muted">Nothing is sent until you choose “Review final package” and confirm.
        Edit the cover letter above to change the email text.</p>
    </Card>
  );
}
