"use client";

import { useEffect, useState } from "react";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Notice } from "@/components/ui/Feedback";
import { Checkbox } from "@/components/ui/Field";
import { errorMessage, postIdempotent } from "@/lib/api/client";
import type { ConfirmationSummary } from "@/lib/api/types";

/**
 * Full-package confirmation (JOB-018, MOB-003). Everything that will be sent is shown here; the Confirm
 * control is enabled only after the user ticks the review box (and acknowledges warnings). The server
 * re-validates the challenge, job, destination, package hash and attachments — this UI decides nothing.
 */
export function ConfirmationPanel({ appId, summary, onDone, onCancel }: { appId: string; summary: ConfirmationSummary;
  onDone: (result: { state: string; submission_mode: string; handoff_url?: string; message: string }) => void; onCancel: () => void }) {
  const [reviewed, setReviewed] = useState(false);
  const [ack, setAck] = useState(summary.warnings.length === 0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [left, setLeft] = useState(() => Math.max(0, new Date(summary.expires_at).getTime() - Date.now()));

  useEffect(() => {
    const t = setInterval(() => setLeft(Math.max(0, new Date(summary.expires_at).getTime() - Date.now())), 1000);
    return () => clearInterval(t);
  }, [summary.expires_at]);

  const confirm = async () => {
    setBusy(true); setError(null);
    try {
      onDone(await postIdempotent(`/applications/${appId}/confirm-submit`, {
        confirmation_id: summary.confirmation_id, challenge: summary.challenge, job_id: summary.job_id,
        package_hash: summary.package_hash, destination_domain: summary.destination_domain,
        attachments_hash: summary.attachments_hash, acknowledge_warnings: ack }, `confirm-${summary.confirmation_id}`));
    } catch (e) { setError(errorMessage(e)); } finally { setBusy(false); }
  };
  const expired = left === 0;
  const email = summary.submission_mode === "email" ? summary.email : null;

  return (
    <Card title="Final review before submission" className="border-primary">
      <Notice tone="warning">{summary.notice}</Notice>
      <dl className="mt-4 grid gap-2 text-sm sm:grid-cols-2">
        <div><dt className="text-text-muted">Job</dt><dd className="font-medium">{summary.job_ref} · {summary.role}</dd></div>
        <div><dt className="text-text-muted">Employer</dt><dd className="font-medium">{summary.employer}</dd></div>
        <div><dt className="text-text-muted">Destination domain</dt><dd className="font-semibold">{summary.destination_domain}</dd></div>
        <div><dt className="text-text-muted">Location eligibility</dt><dd>“{summary.location_eligibility.employer_wording ?? "not stated"}”
          ({summary.location_eligibility.status.replace(/_/g, " ")})</dd></div>
        <div><dt className="text-text-muted">Package</dt><dd>revision {summary.package_revision} · <code className="text-xs">{summary.package_hash.slice(0, 16)}…</code></dd></div>
        <div><dt className="text-text-muted">Submission</dt><dd>{email ? `Emailed from your mailbox (${email.from_address})`
          : summary.submission_mode === "manual_handoff"
            ? "You'll submit on the official page (manual handoff)" : "Sent by an authorized connector"}</dd></div>
      </dl>
      {summary.warnings.length > 0 && (
        <div className="mt-4 space-y-2">
          {summary.warnings.map((w) => <Badge key={w.code} tone="warning" icon="alert">{w.detail}</Badge>)}
          <Checkbox label="I've checked these warnings and want to continue" checked={ack} onChange={(e) => setAck(e.target.checked)} />
        </div>
      )}
      {email && (
        <section aria-label="Email to be sent" className="mt-5 rounded-md border border-border p-3">
          <h3 className="font-semibold">Email</h3>
          <dl className="mt-2 grid gap-1 text-sm">
            <div className="flex flex-wrap gap-2"><dt className="w-16 text-text-muted">From</dt>
              <dd className="break-all font-medium">{email.from_name ? `${email.from_name} <${email.from_address}>` : email.from_address}</dd></div>
            <div className="flex flex-wrap gap-2"><dt className="w-16 text-text-muted">To</dt><dd className="break-all font-semibold">{email.to_address}</dd></div>
            <div className="flex flex-wrap gap-2"><dt className="w-16 text-text-muted">Reply-To</dt><dd className="break-all">{email.from_address}</dd></div>
            <div className="flex flex-wrap gap-2"><dt className="w-16 text-text-muted">Subject</dt><dd className="font-medium">{email.subject}</dd></div>
            <div className="flex flex-wrap gap-2"><dt className="w-16 text-text-muted">Attached</dt><dd>{email.attachment_name} (your CV below, as a PDF)</dd></div>
          </dl>
          <pre className="prose-draft mt-2 max-h-72 overflow-auto rounded border border-border bg-surface-muted p-3 text-sm">{email.body}</pre>
        </section>
      )}
      {!email && summary.email_unavailable_reason && (
        <p className="mt-4 text-xs text-text-muted">Not sent by email: {summary.email_unavailable_reason}</p>)}
      <h3 className="mt-5 font-semibold">CV</h3>
      <pre className="prose-draft mt-1 max-h-72 overflow-auto rounded border border-border bg-surface-muted p-3 text-sm">{summary.resume_text}</pre>
      <h3 className="mt-4 font-semibold">Cover letter</h3>
      <pre className="prose-draft mt-1 max-h-72 overflow-auto rounded border border-border bg-surface-muted p-3 text-sm">{summary.cover_letter_text}</pre>
      <h3 className="mt-4 font-semibold">Answers</h3>
      <dl className="mt-1 space-y-2 text-sm">{summary.answers.map((a) => (
        <div key={a.question}><dt className="font-medium">{a.question} {a.sensitive && <Badge tone="warning">declaration</Badge>}</dt>
          <dd className="text-text-muted">{a.answer || <em>(blank)</em>}</dd></div>))}</dl>
      <h3 className="mt-4 font-semibold">{email ? "Uploaded files (not attached to the email)" : "Attachments"}</h3>
      <ul className="mt-1 text-sm">{summary.attachments.length === 0 ? <li className="text-text-muted">None</li> : summary.attachments.map((a) => (
        <li key={a.asset_id}>{a.filename}{a.download_token && <> · <a href={`/api/v1/assets/download?token=${a.download_token}`}>view</a></>}</li>))}</ul>
      <div className="mt-5 space-y-3 border-t border-border pt-4">
        <Checkbox label="I reviewed every document, answer and attachment above, and they are accurate" checked={reviewed}
          onChange={(e) => setReviewed(e.target.checked)} />
        <p className="text-xs text-text-muted">{expired ? "This confirmation expired — request a new one." :
          `Confirmation expires in ${Math.floor(left / 60000)}:${String(Math.floor((left % 60000) / 1000)).padStart(2, "0")}.`}</p>
        {error && <Notice tone="danger">{error}</Notice>}
        <div className="flex flex-wrap justify-end gap-2">
          <Button variant="quiet" onClick={onCancel}>Back to editing</Button>
          <Button onClick={confirm} loading={busy} disabled={!reviewed || !ack || expired}>
            {email ? "Confirm and send email" : "Confirm submission"}</Button>
        </div>
      </div>
    </Card>
  );
}
