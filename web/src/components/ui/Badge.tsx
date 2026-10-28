import { StatusIcon } from "@/components/ui/Icon";
import { flagLabel, riskInfo, statusInfo, toneClasses, type IconKind, type Tone } from "@/lib/status";

export function Badge({ tone, icon, children, title }: { tone: Tone; icon?: IconKind; children: React.ReactNode;
  title?: string }) {
  return (
    <span title={title}
      className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-medium ${toneClasses[tone]}`}>
      {icon && <StatusIcon kind={icon} />}
      {children}
    </span>
  );
}

export function StatusBadge({ status }: { status: string | null | undefined }) {
  const s = statusInfo(status);
  return <Badge tone={s.tone} icon={s.icon}>{s.label}</Badge>;
}

export function RiskBadge({ level }: { level: string | null | undefined }) {
  const r = riskInfo(level);
  return <Badge tone={r.tone} icon={r.icon}>{r.label}</Badge>;
}

export function FlagList({ flags }: { flags: string[] }) {
  if (!flags.length) return null;
  return (
    <ul className="flex flex-wrap gap-1.5" aria-label="Risk flags">
      {flags.map((f) => (
        <li key={f}><Badge tone="warning" icon="alert">{flagLabel(f)}</Badge></li>
      ))}
    </ul>
  );
}

/** Job-fit score: numeric value always shown; unknown inputs are neutral gray, never green (§D.3.4). */
export function ScorePill({ score, excluded }: { score: number; excluded?: boolean }) {
  if (excluded) return <Badge tone="neutral" icon="dot">Excluded</Badge>;
  const tone: Tone = score >= 70 ? "info" : score >= 45 ? "accent" : "neutral";
  return <Badge tone={tone} title="Fit score — a sorting aid, not a hiring probability">Fit {Math.round(score)}</Badge>;
}
