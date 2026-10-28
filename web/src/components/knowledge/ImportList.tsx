"use client";

import { StatusBadge } from "@/components/ui/Badge";
import type { ImportRecord } from "@/lib/api/types";
import { formatDate } from "@/lib/format";

export function ImportList({ imports }: { imports: ImportRecord[] }) {
  if (!imports.length) return <p className="text-sm text-text-muted">No imports yet.</p>;
  return (
    <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Conversation imports table">
      <table className="w-full min-w-[640px] text-sm">
        <caption className="sr-only">Conversation imports</caption>
        <thead className="text-left text-text-muted">
          <tr><th className="py-2">File</th><th>Source</th><th>Status</th><th>Processed</th><th>New</th>
            <th>Duplicates</th><th>Excluded</th><th>Rejected</th><th>When</th></tr>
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
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
