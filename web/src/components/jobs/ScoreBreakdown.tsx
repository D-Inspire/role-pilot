const LABELS: Record<string, string> = { skills: "Skills & evidence", role: "Role fit", eligibility: "Remote eligibility",
  seniority: "Seniority", compensation: "Compensation", freshness: "Freshness", credibility: "Credibility" };

/** Score breakdown. Unknown inputs are labelled and shown in neutral gray — never as a positive match. */
export function ScoreBreakdown({ breakdown }: { breakdown: Record<string, unknown> }) {
  const comps = (breakdown.components ?? {}) as Record<string, number>;
  const weights = (breakdown.weights ?? {}) as Record<string, number>;
  const unknown = new Set((breakdown.unknown ?? []) as string[]);
  const notes = (breakdown.notes ?? {}) as Record<string, string>;
  return (
    <div>
      <ul className="space-y-2">
        {Object.entries(comps).map(([k, v]) => (
          <li key={k}>
            <div className="flex justify-between text-sm">
              <span>{LABELS[k] ?? k} <span className="text-xs text-text-muted">({Math.round((weights[k] ?? 0) * 100)}%)</span></span>
              <span>{unknown.has(k) ? "unknown" : Math.round(v)}</span>
            </div>
            <div className="mt-1 h-2 rounded-full bg-surface-muted" role="presentation">
              <div className={`h-2 rounded-full ${unknown.has(k) ? "bg-border-strong" : "bg-primary"}`} style={{ width: `${v}%` }} />
            </div>
            {notes[k] && <p className="mt-0.5 text-xs text-text-muted">{notes[k]}</p>}
          </li>
        ))}
      </ul>
      <p className="mt-3 text-xs text-text-muted">{String(breakdown.disclaimer ?? "")} Version {String(breakdown.version ?? "")}.</p>
    </div>
  );
}
