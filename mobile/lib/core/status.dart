import 'package:flutter/material.dart';

import 'theme/app_tokens.dart';

/// Status mapping identical to the web client (PRD §D.3.4). Meaning never relies on color alone:
/// every status has an icon and a text label.
enum Tone { warning, info, accent, success, danger, neutral }

class StatusInfo {
  const StatusInfo(this.tone, this.icon, this.label);
  final Tone tone;
  final IconData icon;
  final String label;
}

const _map = <String, StatusInfo>{
  'draft': StatusInfo(Tone.warning, Icons.edit_outlined, 'Draft'),
  'needs_review': StatusInfo(Tone.warning, Icons.visibility_outlined, 'Needs review'),
  'ready_for_review': StatusInfo(Tone.warning, Icons.visibility_outlined, 'Ready for review'),
  'preparing': StatusInfo(Tone.warning, Icons.edit_outlined, 'Preparing'),
  'approved': StatusInfo(Tone.info, Icons.check, 'Approved'),
  'scheduled': StatusInfo(Tone.info, Icons.schedule, 'Scheduled'),
  'queued': StatusInfo(Tone.info, Icons.schedule, 'Queued'),
  'confirmed_for_submission': StatusInfo(Tone.info, Icons.check, 'Confirmed'),
  'shortlisted': StatusInfo(Tone.info, Icons.check, 'Shortlisted'),
  'publishing': StatusInfo(Tone.accent, Icons.more_horiz, 'Publishing'),
  'submitting': StatusInfo(Tone.accent, Icons.more_horiz, 'Submitting'),
  'published': StatusInfo(Tone.success, Icons.check, 'Published'),
  'submitted': StatusInfo(Tone.success, Icons.check, 'Submitted'),
  'healthy': StatusInfo(Tone.success, Icons.check, 'Healthy'),
  'connected': StatusInfo(Tone.success, Icons.check, 'Connected'),
  'completed': StatusInfo(Tone.success, Icons.check, 'Completed'),
  'open': StatusInfo(Tone.success, Icons.check, 'Open'),
  'failed': StatusInfo(Tone.danger, Icons.warning_amber, 'Failed'),
  'failing': StatusInfo(Tone.danger, Icons.warning_amber, 'Failing'),
  'blocked': StatusInfo(Tone.danger, Icons.warning_amber, 'Blocked'),
  'rejected': StatusInfo(Tone.danger, Icons.warning_amber, 'Rejected'),
  'revoked': StatusInfo(Tone.danger, Icons.warning_amber, 'Revoked'),
  'expired': StatusInfo(Tone.danger, Icons.warning_amber, 'Expired'),
  'blocked_suspected_fraud': StatusInfo(Tone.danger, Icons.warning_amber, 'Possible scam'),
  'insufficient_permissions': StatusInfo(Tone.danger, Icons.warning_amber, 'Missing permissions'),
  'outcome_unknown': StatusInfo(Tone.warning, Icons.help_outline, 'Outcome unknown'),
  'needs_user_action': StatusInfo(Tone.warning, Icons.pan_tool_outlined, 'Needs your action'),
  'manual_pending': StatusInfo(Tone.warning, Icons.pan_tool_outlined, 'Manual step needed'),
  'paused': StatusInfo(Tone.warning, Icons.pause_circle_outline, 'Paused'),
  'cancelled': StatusInfo(Tone.neutral, Icons.circle_outlined, 'Cancelled'),
  'archived': StatusInfo(Tone.neutral, Icons.circle_outlined, 'Archived'),
  'dismissed': StatusInfo(Tone.neutral, Icons.circle_outlined, 'Dismissed'),
  'unknown': StatusInfo(Tone.neutral, Icons.circle_outlined, 'Unknown'),
  'off': StatusInfo(Tone.neutral, Icons.circle_outlined, 'Off'),
  'not_configured': StatusInfo(Tone.neutral, Icons.circle_outlined, 'Not set up'),
};

StatusInfo statusInfo(String? status) =>
    _map[status ?? 'unknown'] ?? StatusInfo(Tone.neutral, Icons.circle_outlined, (status ?? 'unknown').replaceAll('_', ' '));

StatusInfo riskInfo(String? level) => switch (level) {
      'low' => const StatusInfo(Tone.success, Icons.check, 'Low risk'),
      'medium' => const StatusInfo(Tone.warning, Icons.help_outline, 'Medium risk'),
      'high' => const StatusInfo(Tone.danger, Icons.warning_amber, 'High risk'),
      _ => const StatusInfo(Tone.neutral, Icons.circle_outlined, 'Risk unknown'),
    };

/// (background, foreground) for a tone — soft background + darkened text that passes 4.5:1 (§D.3.6).
(Color, Color) toneColors(AppColors c, Tone tone) => switch (tone) {
      Tone.warning => (c.warningSoft, c.warningText),
      Tone.info => (c.infoSoft, c.infoText),
      Tone.accent => (c.accentSoft, c.accentText),
      Tone.success => (c.successSoft, c.successText),
      Tone.danger => (c.dangerSoft, c.dangerText),
      Tone.neutral => (c.surfaceMuted, c.textMuted),
    };

const flagLabels = <String, String>{
  'unsupported_personal_claim': 'Personal claim without evidence',
  'personal_experience': 'Uses personal experience',
  'uncertain_research': 'Research is uncertain',
  'sensitive_topic': 'Sensitive topic',
  'misleading_certainty': 'Misleading certainty',
  'privacy_exposure': 'Possible private data',
  'unsupported_breaking_label': "'Breaking' without recent evidence",
  'unsupported_factual_claim': 'Unsupported factual claim',
  'repetitive': 'Similar to earlier posts',
  'clickbait': 'Hype or clickbait wording',
};
