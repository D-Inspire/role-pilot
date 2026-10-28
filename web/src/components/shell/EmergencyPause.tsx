"use client";

import { useState } from "react";
import { FiPause, FiPlay } from "react-icons/fi";

import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { api, errorMessage } from "@/lib/api/client";
import { useApi } from "@/lib/api/hooks";
import type { PolicySummary } from "@/lib/api/types";

/**
 * Always-visible emergency control (§6.2, §11.4). Pauses publishing AND job submissions in the
 * backend; the button reflects confirmed server state only — never an optimistic toggle.
 */
export function EmergencyPause({ compact = false }: { compact?: boolean }) {
  const { data, mutate } = useApi<PolicySummary>("/publishing/policy", { refreshInterval: 30_000 });
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const paused = data?.publishing_paused ?? false;

  const apply = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.post("/publishing/pause", { paused: !paused });
      await api.post("/jobs/pause", { scope: "submissions", paused: !paused });
      await mutate();
      setOpen(false);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <button onClick={() => setOpen(true)} disabled={!data}
        className={`inline-flex min-h-11 items-center gap-2 rounded-md border px-3 text-sm font-semibold
          ${paused ? "border-warning bg-warning-soft text-warning-text" : "border-danger/60 bg-danger-soft text-danger-text"}`}
        aria-label={paused ? "Automation is paused. Resume automation" : "Pause all automation"}>
        {paused ? <FiPlay aria-hidden="true" /> : <FiPause aria-hidden="true" />}
        {!compact && (paused ? "Automation paused — resume" : "Pause all automation")}
      </button>
      <ConfirmDialog open={open} title={paused ? "Resume automation?" : "Pause all automation?"}
        confirmLabel={paused ? "Resume" : "Pause everything"} destructive={!paused} busy={busy}
        onCancel={() => setOpen(false)} onConfirm={apply}>
        {paused ? (
          <p>Scheduled posts will be allowed to publish again and application submissions will be accepted.
            Nothing that was cancelled will restart on its own.</p>
        ) : (
          <p>Every scheduled or automatic post stops before it is sent, and no application submission can start.
            Anything already being sent to a platform may still complete — its real outcome will be reported.</p>
        )}
        {error && <p className="mt-2 text-danger-text" role="alert">{error}</p>}
      </ConfirmDialog>
    </>
  );
}
