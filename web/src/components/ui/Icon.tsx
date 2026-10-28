import {
  FiAlertTriangle,
  FiCheck,
  FiCircle,
  FiClock,
  FiEdit3,
  FiEye,
  FiHelpCircle,
  FiLoader,
  FiPauseCircle,
} from "react-icons/fi";

import type { IconKind } from "@/lib/status";

const ICONS = {
  pencil: FiEdit3,
  eye: FiEye,
  check: FiCheck,
  clock: FiClock,
  spinner: FiLoader,
  alert: FiAlertTriangle,
  question: FiHelpCircle,
  hand: FiPauseCircle,
  dot: FiCircle,
} as const;

export function StatusIcon({ kind, className = "" }: { kind: IconKind; className?: string }) {
  const Cmp = ICONS[kind];
  // Spinner animates only when the user hasn't asked for reduced motion (motion-safe).
  const spin = kind === "spinner" ? "motion-safe:animate-spin" : "";
  return <Cmp aria-hidden="true" className={`h-3.5 w-3.5 shrink-0 ${spin} ${className}`} />;
}
