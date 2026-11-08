/**
 * Semantic status mapping shared by every screen (PRD §D.3.4). Identical labels/tones are used in the
 * Flutter app. Meaning is never conveyed by color alone: every status has an icon and a text label.
 */
export type Tone = "warning" | "info" | "accent" | "success" | "danger" | "neutral";
export type IconKind = "pencil" | "eye" | "check" | "clock" | "spinner" | "alert" | "question" | "hand" | "dot";

type StatusInfo = { tone: Tone; icon: IconKind; label: string };

const MAP: Record<string, StatusInfo> = {
  draft: { tone: "warning", icon: "pencil", label: "Draft" },
  needs_review: { tone: "warning", icon: "eye", label: "Needs review" },
  ready_for_review: { tone: "warning", icon: "eye", label: "Ready for review" },
  preparing: { tone: "warning", icon: "pencil", label: "Preparing" },
  approved: { tone: "info", icon: "check", label: "Approved" },
  scheduled: { tone: "info", icon: "clock", label: "Scheduled" },
  queued: { tone: "info", icon: "clock", label: "Queued" },
  confirmed_for_submission: { tone: "info", icon: "check", label: "Confirmed" },
  shortlisted: { tone: "info", icon: "check", label: "Shortlisted" },
  publishing: { tone: "accent", icon: "spinner", label: "Publishing" },
  submitting: { tone: "accent", icon: "spinner", label: "Submitting" },
  running: { tone: "accent", icon: "spinner", label: "Running" },
  published: { tone: "success", icon: "check", label: "Published" },
  submitted: { tone: "success", icon: "check", label: "Submitted" },
  healthy: { tone: "success", icon: "check", label: "Healthy" },
  completed: { tone: "success", icon: "check", label: "Completed" },
  connected: { tone: "success", icon: "check", label: "Connected" },
  open: { tone: "success", icon: "check", label: "Open" },
  failed: { tone: "danger", icon: "alert", label: "Failed" },
  failing: { tone: "danger", icon: "alert", label: "Failing" },
  blocked: { tone: "danger", icon: "alert", label: "Blocked" },
  rejected: { tone: "danger", icon: "alert", label: "Rejected" },
  revoked: { tone: "danger", icon: "alert", label: "Revoked" },
  expired: { tone: "danger", icon: "alert", label: "Expired" },
  blocked_suspected_fraud: { tone: "danger", icon: "alert", label: "Possible scam" },
  insufficient_permissions: { tone: "danger", icon: "alert", label: "Missing permissions" },
  outcome_unknown: { tone: "warning", icon: "question", label: "Outcome unknown" },
  needs_user_action: { tone: "warning", icon: "hand", label: "Needs your action" },
  manual_pending: { tone: "warning", icon: "hand", label: "Manual step needed" },
  cancelled: { tone: "neutral", icon: "dot", label: "Cancelled" },
  archived: { tone: "neutral", icon: "dot", label: "Archived" },
  dismissed: { tone: "neutral", icon: "dot", label: "Dismissed" },
  skipped: { tone: "neutral", icon: "dot", label: "Skipped" },
  unknown: { tone: "neutral", icon: "dot", label: "Unknown" },
  paused: { tone: "warning", icon: "hand", label: "Paused" },
  off: { tone: "neutral", icon: "dot", label: "Off" },
  not_configured: { tone: "neutral", icon: "dot", label: "Not set up" },
};

export function statusInfo(status: string | null | undefined): StatusInfo {
  if (!status) return MAP.unknown!;
  return MAP[status] ?? { tone: "neutral", icon: "dot", label: status.replace(/_/g, " ") };
}

export function riskInfo(level: string | null | undefined): StatusInfo {
  if (level === "low") return { tone: "success", icon: "check", label: "Low risk" };
  if (level === "medium") return { tone: "warning", icon: "question", label: "Medium risk" };
  if (level === "high") return { tone: "danger", icon: "alert", label: "High risk" };
  return { tone: "neutral", icon: "dot", label: "Risk unknown" };
}

/** Badge classes: soft background + darkened text variant that passes 4.5:1 (PRD §D.3.6). */
export const toneClasses: Record<Tone, string> = {
  warning: "bg-warning-soft text-warning-text border-warning/40",
  info: "bg-info-soft text-info-text border-info/40",
  accent: "bg-accent-soft text-accent-text border-accent/40",
  success: "bg-success-soft text-success-text border-success/40",
  danger: "bg-danger-soft text-danger-text border-danger/40",
  neutral: "bg-surface-muted text-text-muted border-border",
};

export const FLAG_LABELS: Record<string, string> = {
  unsupported_personal_claim: "Personal claim without evidence",
  personal_experience: "Uses personal experience",
  uncertain_research: "Research is uncertain",
  sensitive_topic: "Sensitive topic",
  misleading_certainty: "Misleading certainty",
  privacy_exposure: "Possible private data",
  unsupported_breaking_label: "'Breaking' without recent evidence",
  unsupported_factual_claim: "Unsupported factual claim",
  repetitive: "Similar to earlier posts",
  clickbait: "Hype or clickbait wording",
  sample_data_not_current_news: "Sample data — not current news",
  sensitive_subject: "Sensitive subject",
  source_contains_instructions: "Source contained instructions (ignored)",
};

export const flagLabel = (f: string) => FLAG_LABELS[f] ?? f.replace(/_/g, " ");
