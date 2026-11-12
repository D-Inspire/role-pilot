"use client";

import { useState } from "react";
import { mutate } from "swr";

import { StatusBadge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { api, errorMessage } from "@/lib/api/client";
import type { ImportRecord } from "@/lib/api/types";
import { formatDate } from "@/lib/format";

/** Imports, the conversations they brought in, and the profile built from them all change when an import is deleted. */
const AFFECTED = ["/imports", "/conversations", "/profile"];

export function ImportList({ imports }: { imports: ImportRecord[] }) {
  const [toDelete, setToDelete] = useState<ImportRecord | null>(null);
  const [error, setError] = useState<string | null>(null);

  const remove = async () => {
    const imp = toDelete;
    setToDelete(null);
    if (!imp) return;
    setError(null);
    try {
      await api.delete(`/imports/${imp.id}`, { params: { confirm: true } });
      await mutate((key) => typeof key === "string" && AFFECTED.some((p) => key.startsWith(p)));
    } catch (e) { setError(errorMessage(e, "Couldn't delete the import")); }
  };

  if (!imports.length) return <p className="text-sm text-text-muted">No imports yet.</p>;
  return (
    <>
      {error && <p role="alert" className="mb-2 text-sm text-danger-text">{error}</p>}
      <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Conversation imports table">
        <table className="w-full min-w-[720px] text-sm">
          <caption className="sr-only">Conversation imports</caption>
          <thead className="text-left text-text-muted">
            <tr><th className="py-2">File</th><th>Source</th><th>Status</th><th>Processed</th><th>New</th>
              <th>Duplicates</th><th>Excluded</th><th>Rejected</th><th>When</th><th><span className="sr-only">Actions</span></th></tr>
          </thead>
          <tbody className="divide-y divide-border">
            {imports.map((i) => (
              <tr key={i.id}>
                <td className="py-2">{i.source_filename}</td>
                <td>{i.provider}</td>
                <td><StatusBadge status={i.import_status === "processing" ? "running" : i.import_status.startsWith("completed")
                  ? "completed" : i.import_status} />{i.import_status === "processing" && ` ${i.progress_percent}%`}
                  {i.error_message && <p className="text-xs text-danger-text">{i.error_message}</p>}</td>
                <td>{i.message_count}</td><td>{i.new_message_count}</td><td>{i.duplicate_count}</td>
                <td>{i.excluded_count}</td><td>{i.rejected_count}</td><td>{formatDate(i.created_at)}</td>
                <td><Button size="sm" variant="danger" disabled={i.import_status === "processing"}
                  aria-label={`Delete import ${i.source_filename}`} onClick={() => setToDelete(i)}>Delete</Button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <ConfirmDialog open={!!toDelete} title="Delete this import?" confirmLabel="Delete import" destructive
        onCancel={() => setToDelete(null)} onConfirm={remove}>
        <p>“{toDelete?.source_filename}” is removed from your imports
          {toDelete && toDelete.conversation_count > 0
            ? `, together with the ${toDelete.conversation_count} conversation(s) it brought in, their search index entries and embeddings. Profile claims that relied only on them are removed`
            : ". It didn't add any conversations, so nothing else changes"}. This can’t be undone, but you can upload the file
          again afterwards.</p>
      </ConfirmDialog>
    </>
  );
}
