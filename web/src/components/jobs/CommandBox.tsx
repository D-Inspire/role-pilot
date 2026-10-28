"use client";

import { useState } from "react";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Feedback";
import { api, errorMessage } from "@/lib/api/client";
import type { CommandResult } from "@/lib/api/types";

const EXAMPLES = ["Find remote React/Next.js jobs worldwide", "Show the top 10 that accept applicants from Nigeria",
  "Exclude unpaid internships", "Prepare an application for job J-123", "Stop job applications"];

/** Shows the interpreted action and the server's policy result BEFORE anything runs (§B.9.1, D.2.2). */
export function CommandBox({ onExecuted }: { onExecuted?: () => void }) {
  const [text, setText] = useState("");
  const [cmd, setCmd] = useState<CommandResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const interpret = async () => {
    if (!text.trim()) return;
    setBusy(true); setError(null);
    try { setCmd((await api.post<CommandResult>("/commands", { text })).data); }
    catch (e) { setError(errorMessage(e)); } finally { setBusy(false); }
  };
  const execute = async () => {
    if (!cmd) return;
    setBusy(true); setError(null);
    try { setCmd((await api.post<CommandResult>(`/commands/${cmd.command_id}/execute`)).data); onExecuted?.(); }
    catch (e) { setError(errorMessage(e)); } finally { setBusy(false); }
  };
  const allowed = Boolean((cmd?.policy_result as { allowed?: boolean } | undefined)?.allowed);
  const note = (cmd?.policy_result as { note?: string; reason?: string } | undefined);

  return (
    <div className="rounded-md border border-border bg-surface p-4">
      <label htmlFor="command" className="text-sm font-medium">Tell RolePilot what to do</label>
      <div className="mt-1 flex flex-wrap gap-2">
        <input id="command" value={text} onChange={(e) => { setText(e.target.value); setCmd(null); }}
          onKeyDown={(e) => e.key === "Enter" && interpret()} list="command-examples" placeholder={EXAMPLES[0]}
          className="min-h-11 min-w-0 flex-1 rounded-md border border-border-strong bg-surface px-3" />
        <datalist id="command-examples">{EXAMPLES.map((x) => <option key={x} value={x} />)}</datalist>
        <Button variant="secondary" onClick={interpret} loading={busy && !cmd}>Interpret</Button>
      </div>
      {error && <div className="mt-2"><Notice tone="danger">{error}</Notice></div>}
      {cmd && (
        <div className="mt-3 space-y-2 text-sm" aria-live="polite">
          <div className="flex flex-wrap items-center gap-2">
            <span>Proposed action:</span><Badge tone="accent">{cmd.parsed_intent.replace(/_/g, " ")}</Badge>
            {cmd.target_job_id && <Badge tone="info">{cmd.target_job_id}</Badge>}
            {cmd.confirmation_required && <Badge tone="warning" icon="hand">High impact</Badge>}
            <Badge tone={allowed ? "success" : "neutral"} icon={allowed ? "check" : "dot"}>{allowed ? "Allowed by policy" : `Not run: ${note?.reason ?? ""}`}</Badge>
          </div>
          {cmd.clarification_question && <Notice tone="warning">{cmd.clarification_question}</Notice>}
          {note?.note && <p className="text-text-muted">{note.note}</p>}
          {cmd.status === "proposed" && allowed && <Button size="sm" onClick={execute} loading={busy}>Run this action</Button>}
          {cmd.status === "executed" && <Notice tone="success">Done.{" "}
            {"jobs" in cmd.result ? `${(cmd.result.jobs as unknown[]).length} jobs listed below.` : ""}</Notice>}
          {cmd.status === "rejected" && <Notice tone="danger">{String((cmd.result as { message?: string }).message ?? "Blocked by policy.")}</Notice>}
          {"jobs" in cmd.result && (
            <ul className="divide-y divide-border">{(cmd.result.jobs as { job_id: string; ref: string; title: string; employer: string;
              eligibility: string; score: number }[]).map((j) => (
              <li key={j.job_id} className="py-1"><a href={`/jobs/${j.job_id}`}>{j.ref} · {j.title}</a> — {j.employer}
                <span className="text-text-muted"> · fit {Math.round(j.score)} · {j.eligibility}</span></li>))}</ul>
          )}
        </div>
      )}
    </div>
  );
}
