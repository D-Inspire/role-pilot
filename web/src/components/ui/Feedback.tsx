import { FiAlertTriangle, FiInfo } from "react-icons/fi";

export function Notice({ tone = "info", title, children }: { tone?: "info" | "warning" | "danger" | "success";
  title?: string; children: React.ReactNode }) {
  const cls = {
    info: "border-info/40 bg-info-soft text-info-text",
    warning: "border-warning/40 bg-warning-soft text-warning-text",
    danger: "border-danger/40 bg-danger-soft text-danger-text",
    success: "border-success/40 bg-success-soft text-success-text",
  }[tone];
  const Icon = tone === "info" || tone === "success" ? FiInfo : FiAlertTriangle;
  return (
    <div role={tone === "danger" ? "alert" : "status"}
      className={`flex gap-3 rounded-md border p-3 text-sm [&_a]:font-semibold [&_a]:text-current [&_a]:underline ${cls}`}>
      <Icon aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0" />
      <div>
        {title && <p className="font-semibold">{title}</p>}
        <div>{children}</div>
      </div>
    </div>
  );
}

export function EmptyState({ title, children, action }: { title: string; children?: React.ReactNode;
  action?: React.ReactNode }) {
  return (
    <div className="rounded-md border border-dashed border-border bg-surface p-8 text-center">
      <p className="font-medium text-text">{title}</p>
      {children && <div className="mx-auto mt-1 max-w-prose text-sm text-text-muted">{children}</div>}
      {action && <div className="mt-4 flex justify-center">{action}</div>}
    </div>
  );
}

/** Loading placeholder: soft shimmer that becomes static under reduced motion (§D.3.7). */
export function Skeleton({ lines = 3 }: { lines?: number }) {
  return (
    <div role="status" aria-busy="true" aria-label="Loading" className="space-y-2">
      {Array.from({ length: lines }).map((_, i) => (
        <div key={i} className="h-4 rounded bg-surface-muted motion-safe:animate-pulse"
          style={{ width: `${90 - i * 12}%` }} />
      ))}
    </div>
  );
}

export function ErrorState({ error, retry }: { error: unknown; retry?: () => void }) {
  return (
    <Notice tone="danger" title="We couldn't load this">
      <p>{error instanceof Error ? "Check your connection and try again." : String(error)}</p>
      {retry && <button className="mt-2 underline" onClick={retry}>Try again</button>}
    </Notice>
  );
}
