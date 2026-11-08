import Link from "next/link";

import { RiskBadge, StatusBadge } from "@/components/ui/Badge";
import type { Draft } from "@/lib/api/types";
import { formatDate } from "@/lib/format";

export function DraftRow({ d }: { d: Draft }) {
  return (
    <li className="flex flex-wrap items-center justify-between gap-3 p-3">
      <div className="min-w-0 flex-1">
        <Link href={`/studio/${d.id}`} className="font-medium">{d.hook || d.content.slice(0, 80)}</Link>
        <p className="text-xs text-text-muted">{d.platform} · {d.category} · rev {d.revision_number} · {formatDate(d.updated_at)}
          {" · "}{d.image?.status === "attached" ? "with photo" : "text only"}</p>
      </div>
      <div className="flex items-center gap-2"><RiskBadge level={d.risk_level} /><StatusBadge status={d.status} /></div>
    </li>
  );
}
