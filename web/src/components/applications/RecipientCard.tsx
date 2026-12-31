"use client";

import { useState } from "react";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Notice } from "@/components/ui/Feedback";
import { Input } from "@/components/ui/Field";
import { api, errorMessage } from "@/lib/api/client";
import { useApi } from "@/lib/api/hooks";
import type { RecipientInfo, RecipientSignal } from "@/lib/api/types";

const SOURCE_LABEL: Record<string, string> = { source_field: "the job's apply link", extracted: "found in the job post",
  user: "entered by you" };
const SIGNAL_TONE: Record<string, "info" | "warning" | "danger"> = { info: "info", warning: "warning", high: "danger" };

function Signals({ signals }: { signals: RecipientSignal[] }) {
  if (!signals.length) return null;
  return (
    <ul className="mt-1 space-y-1">
      {signals.map((s) => <li key={s.code}><Notice tone={SIGNAL_TONE[s.severity] ?? "warning"}>{s.detail}</Notice></li>)}
    </ul>
  );
}

/**
 * Who this application will be emailed to (MAIL-002…004). RolePilot only *finds* addresses in the job post (pattern
 * matching, never AI); the user always picks or types the recipient. Changing it invalidates any confirmation.
 */
export function RecipientCard({ appId, onChanged }: { appId: string; onChanged?: () => void }) {
  const { data, mutate } = useApi<RecipientInfo>(`/applications/${appId}/recipient-candidates`);
  const [typed, setTyped] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const save = async (email: string | null, label: string) => {
    setBusy(label); setError(null);
    try {
      const r = (await api.patch<RecipientInfo>(`/applications/${appId}/email`, { recipient_email: email })).data;
      await mutate(r, { revalidate: false });
      setTyped("");
      onChanged?.();
    } catch (e) { setError(errorMessage(e)); } finally { setBusy(null); }
  };

  if (!data) return null;
  const current = data.recipient_email;
  const others = data.candidates.filter((c) => c.email.toLowerCase() !== current?.toLowerCase());

  return (
    <Card title="Email this application to">
      <div className="space-y-3 text-sm">
        {current ? (
          <div>
            <p><strong className="break-all">{current}</strong></p>
            <p className="text-xs text-text-muted">{SOURCE_LABEL[data.recipient_source ?? ""] ?? data.recipient_source}</p>
            <Signals signals={data.signals} />
            {data.editable && <Button size="sm" variant="quiet" className="mt-1" loading={busy === "clear"}
              onClick={() => save(null, "clear")}>Remove</Button>}
          </div>
        ) : (
          <p className="text-text-muted">No recipient chosen. Pick an address from the job post or type one in.</p>
        )}

        {others.length > 0 && (
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wide text-text-muted">Found in the job post</h3>
            <ul className="mt-1 space-y-3">
              {others.map((c) => (
                <li key={c.email}>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="break-all font-medium">{c.email}</span>
                    {data.editable && <Button size="sm" variant="secondary" loading={busy === c.email}
                      onClick={() => save(c.email, c.email)}>Use this</Button>}
                  </div>
                  <p className="text-xs text-text-muted">
                    {c.email === data.suggested && <Badge tone="info">Suggested</Badge>}{" "}
                    {c.source === "source_field" ? "From the job's apply link." : <>“{c.excerpt}”</>}
                    {c.obfuscated && " (written in a spam-safe way, e.g. “name [at] company [dot] com”)"}</p>
                  <Signals signals={c.signals} />
                </li>
              ))}
            </ul>
          </div>
        )}

        {data.editable && (
          <form className="flex flex-wrap items-end gap-2" onSubmit={(e) => { e.preventDefault(); void save(typed.trim(), "typed"); }}>
            <div className="min-w-0 flex-1"><Input label="Or type an address" type="email" inputMode="email"
              autoComplete="off" value={typed} onChange={(e) => setTyped(e.target.value)} placeholder="jobs@company.com" /></div>
            <Button size="sm" type="submit" disabled={!typed.trim()} loading={busy === "typed"}>Save</Button>
          </form>
        )}
        {error && <Notice tone="danger">{error}</Notice>}
        <p className="text-xs text-text-muted">Choosing a recipient sends nothing. With a connected mailbox, the application is
          emailed only after you review and confirm it. Changing the recipient cancels any pending confirmation.</p>
      </div>
    </Card>
  );
}
