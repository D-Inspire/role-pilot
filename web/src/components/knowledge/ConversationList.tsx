"use client";

import { useState } from "react";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { Input } from "@/components/ui/Field";
import { api, errorMessage } from "@/lib/api/client";
import { useApi } from "@/lib/api/hooks";
import type { Conversation } from "@/lib/api/types";

export function ConversationList() {
  const [q, setQ] = useState("");
  const { data, mutate } = useApi<Conversation[]>(`/conversations?limit=200${q ? `&q=${encodeURIComponent(q)}` : ""}`);
  const [toDelete, setToDelete] = useState<Conversation | null>(null);
  const [error, setError] = useState<string | null>(null);

  const toggle = async (c: Conversation) => {
    setError(null);
    try {
      await api.patch(`/conversations/${c.id}`, { privacy_status: c.privacy_status === "included" ? "excluded" : "included" });
      await mutate();
    } catch (e) { setError(errorMessage(e)); }
  };
  const remove = async () => {
    if (!toDelete) return;
    try {
      await api.post("/conversations/delete", { conversation_ids: [toDelete.id], confirm: true });
      setToDelete(null);
      await mutate();
    } catch (e) { setError(errorMessage(e)); }
  };

  return (
    <div className="space-y-3">
      <Input label="Search conversations" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Title contains…" />
      {error && <p role="alert" className="text-sm text-danger-text">{error}</p>}
      {data && data.length === 0 && (
        <p className="text-sm text-text-muted">{q ? "No conversations match that search."
          : "No conversations yet. They appear here once an import finishes successfully — check its status in the import list."}</p>
      )}
      {!!data?.length && <ul className="divide-y divide-border rounded-md border border-border bg-surface">
        {(data ?? []).map((c) => (
          <li key={c.id} className="flex flex-wrap items-center justify-between gap-2 p-3">
            <div className="min-w-0">
              <p className="truncate font-medium">{c.title}</p>
              <p className="text-xs text-text-muted">{c.provider} · {c.message_count} messages
                {c.sensitive_categories.length > 0 && ` · sensitive: ${c.sensitive_categories.join(", ")}`}</p>
            </div>
            <div className="flex items-center gap-2">
              <Badge tone={c.privacy_status === "included" ? "info" : "neutral"} icon={c.privacy_status === "included" ? "check" : "dot"}>
                {c.privacy_status === "included" ? "Included in analysis" : "Excluded"}</Badge>
              <Button size="sm" variant="secondary" onClick={() => toggle(c)}>
                {c.privacy_status === "included" ? "Exclude" : "Include"}</Button>
              <Button size="sm" variant="danger" onClick={() => setToDelete(c)}>Delete</Button>
            </div>
          </li>
        ))}
      </ul>}
      <ConfirmDialog open={!!toDelete} title="Delete this conversation?" confirmLabel="Delete permanently" destructive
        onCancel={() => setToDelete(null)} onConfirm={remove}>
        <p>“{toDelete?.title}” and its messages, search index entries and embeddings will be deleted. Profile claims
          that relied only on it will be removed. This can’t be undone, and it won’t come back if you re-import the same export.</p>
      </ConfirmDialog>
    </div>
  );
}
