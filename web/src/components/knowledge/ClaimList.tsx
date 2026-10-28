"use client";

import { useState } from "react";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Textarea } from "@/components/ui/Field";
import { api, errorMessage } from "@/lib/api/client";
import type { Claim } from "@/lib/api/types";

const TYPE_LABEL: Record<string, string> = {
  demonstrated_skill: "Demonstrated skill",
  stated_experience: "Stated experience",
  emerging_interest: "Emerging interest",
  unsupported_assumption: "Unverified hypothesis",
  opinion_pattern: "Opinion pattern",
  communication_style: "Writing style",
};

const STATUS_TONE: Record<string, "success" | "warning" | "info" | "danger" | "neutral"> = {
  evidence_backed: "info", hypothesis: "warning", user_approved: "success", user_corrected: "success",
  rejected: "neutral",
};

export function ClaimList({ claims, onChange }: { claims: Claim[]; onChange: () => void }) {
  const [editing, setEditing] = useState<string | null>(null);
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);

  const act = async (id: string, action: string, claim_text?: string) => {
    setError(null);
    try {
      await api.patch(`/profile/claims/${id}`, { action, claim_text });
      setEditing(null);
      onChange();
    } catch (e) { setError(errorMessage(e)); }
  };

  return (
    <div className="space-y-3">
      {error && <p role="alert" className="text-sm text-danger-text">{error}</p>}
      {claims.map((c) => (
        <article key={c.id} className={`rounded-md border border-border p-4 ${c.is_active ? "bg-surface" : "bg-surface-muted"}`}>
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-semibold">{c.subject}</span>
            <Badge tone="accent">{TYPE_LABEL[c.claim_type] ?? c.claim_type}</Badge>
            <Badge tone={STATUS_TONE[c.verification_status] ?? "neutral"}
              icon={c.verification_status === "hypothesis" ? "question" : "check"}>
              {c.verification_status.replace(/_/g, " ")}</Badge>
            <span className="text-xs text-text-muted">confidence {Math.round(c.confidence * 100)}%</span>
          </div>
          {editing === c.id ? (
            <div className="mt-3 space-y-2">
              <Textarea label="Correct this claim" value={text} onChange={(e) => setText(e.target.value)} rows={3} />
              <div className="flex gap-2">
                <Button size="sm" onClick={() => act(c.id, "correct", text)}>Save correction</Button>
                <Button size="sm" variant="quiet" onClick={() => setEditing(null)}>Cancel</Button>
              </div>
            </div>
          ) : <p className="mt-2 max-w-prose text-sm">{c.claim_text}</p>}
          {c.evidence_references.length > 0 && (
            <details className="mt-2 text-sm">
              <summary className="cursor-pointer text-primary">Evidence ({c.evidence_references.length})</summary>
              <ul className="mt-2 space-y-2">
                {(c.evidence_references as { excerpt?: string; conversation_title?: string; timestamp?: string;
                  signal?: string }[]).map((e, i) => (
                  <li key={i} className="rounded border border-border bg-surface-muted p-2">
                    <p className="text-xs text-text-muted">{e.conversation_title ?? "Your input"} · {e.signal}
                      {e.timestamp && ` · ${new Date(e.timestamp).toLocaleDateString()}`}</p>
                    {e.excerpt && <p className="mt-1">“{e.excerpt}”</p>}
                  </li>
                ))}
              </ul>
            </details>
          )}
          {c.is_active && c.verification_status !== "rejected" && editing !== c.id && (
            <div className="mt-3 flex flex-wrap gap-2">
              <Button size="sm" variant="secondary" onClick={() => act(c.id, "approve")}>Approve</Button>
              <Button size="sm" variant="quiet" onClick={() => { setEditing(c.id); setText(c.claim_text); }}>Correct</Button>
              <Button size="sm" variant="danger" onClick={() => act(c.id, "reject")}>Reject</Button>
            </div>
          )}
        </article>
      ))}
    </div>
  );
}
