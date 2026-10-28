"use client";

import { StatusBadge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { api } from "@/lib/api/client";
import type { Pillar } from "@/lib/api/types";

export function PillarList({ pillars, onChange }: { pillars: Pillar[]; onChange: () => void }) {
  const act = async (id: string, action: string) => {
    await api.patch(`/profile/pillars/${id}`, { action });
    onChange();
  };
  return (
    <ul className="grid gap-3 sm:grid-cols-2">
      {pillars.map((p) => (
        <li key={p.id} className="rounded-md border border-border bg-surface p-4">
          <div className="flex items-center justify-between gap-2">
            <h3 className="font-semibold">{p.name}</h3>
            <StatusBadge status={p.status === "proposed" ? "needs_review" : p.status} />
          </div>
          <p className="mt-1 text-sm text-text-muted">{p.description}</p>
          <p className="mt-1 text-xs text-text-muted">Subjects: {p.subjects.join(", ")}</p>
          {p.status !== "approved" && (
            <div className="mt-3 flex gap-2">
              <Button size="sm" onClick={() => act(p.id, "approve")}>Approve pillar</Button>
              {p.status !== "rejected" && <Button size="sm" variant="quiet" onClick={() => act(p.id, "reject")}>Reject</Button>}
            </div>
          )}
        </li>
      ))}
    </ul>
  );
}
