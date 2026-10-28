"use client";

import { useEffect, useRef } from "react";

import { Button } from "@/components/ui/Button";

/**
 * Accessible confirmation dialog for destructive or high-impact actions (§6.5, §D.3.7).
 * Calm plain wording, consequences shown, primary action on the right. Focus is trapped while open
 * and returned to the trigger afterwards; Escape cancels.
 */
export function ConfirmDialog({ open, title, children, confirmLabel, onConfirm, onCancel, destructive, busy,
  confirmDisabled }: {
  open: boolean;
  title: string;
  children: React.ReactNode;
  confirmLabel: string;
  onConfirm: () => void;
  onCancel: () => void;
  destructive?: boolean;
  busy?: boolean;
  confirmDisabled?: boolean;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const previous = useRef<Element | null>(null);

  useEffect(() => {
    if (!open) return;
    previous.current = document.activeElement;
    const node = ref.current;
    node?.querySelector<HTMLElement>("[data-autofocus]")?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onCancel();
      if (e.key === "Tab" && node) {
        const items = Array.from(node.querySelectorAll<HTMLElement>("button, a[href], input, textarea, select"))
          .filter((el) => !el.hasAttribute("disabled"));
        if (!items.length) return;
        const first = items[0]!;
        const last = items[items.length - 1]!;
        if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
        else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
      }
    };
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("keydown", onKey);
      (previous.current as HTMLElement | null)?.focus?.();
    };
  }, [open, onCancel]);

  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-text/30 p-4 sm:items-center">
      <div ref={ref} role="dialog" aria-modal="true" aria-labelledby="confirm-title"
        className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-lg border border-border bg-surface p-6 shadow-soft">
        <h2 id="confirm-title" className="text-lg font-semibold text-text">{title}</h2>
        <div className="mt-3 text-sm leading-relaxed text-text-muted">{children}</div>
        <div className="mt-6 flex flex-wrap justify-end gap-2">
          <Button variant="quiet" onClick={onCancel} data-autofocus>Cancel</Button>
          <Button variant={destructive ? "danger" : "primary"} onClick={onConfirm} loading={busy}
            disabled={confirmDisabled}>{confirmLabel}</Button>
        </div>
      </div>
    </div>
  );
}
