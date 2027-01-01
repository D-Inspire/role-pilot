import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../network/api_client.dart';
import '../status.dart';
import '../theme/app_theme.dart';
import '../theme/app_tokens.dart';
import 'motion.dart';

class ToneChip extends StatelessWidget {
  const ToneChip({super.key, required this.tone, required this.label, this.icon});
  final Tone tone;
  final String label;
  final IconData? icon;

  @override
  Widget build(BuildContext context) {
    final (bg, fg) = toneColors(context.colors, tone);
    return Semantics(
      label: label,
      excludeSemantics: true,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
        decoration: BoxDecoration(color: bg, borderRadius: BorderRadius.circular(AppRadius.pill),
            border: Border.all(color: fg.withValues(alpha: 0.18))),
        child: Row(mainAxisSize: MainAxisSize.min, children: [
          if (icon != null) ...[Icon(icon, size: 14, color: fg), const SizedBox(width: 4)],
          Flexible(child: Text(label, style: TextStyle(color: fg, fontSize: AppFontSize.xs, fontWeight: FontWeight.w600))),
        ]),
      ),
    );
  }
}

class StatusChip extends StatelessWidget {
  const StatusChip(this.status, {super.key});
  final String? status;
  @override
  Widget build(BuildContext context) {
    final s = statusInfo(status);
    return ToneChip(tone: s.tone, label: s.label, icon: s.icon);
  }
}

class RiskChip extends StatelessWidget {
  const RiskChip(this.level, {super.key});
  final String? level;
  @override
  Widget build(BuildContext context) {
    final r = riskInfo(level);
    return ToneChip(tone: r.tone, label: r.label, icon: r.icon);
  }
}

/// Numeric fit score; unknown/excluded is neutral gray, never green (§D.3.4).
class ScoreChip extends StatelessWidget {
  const ScoreChip(this.score, {super.key, this.excluded = false});
  final num score;
  final bool excluded;
  @override
  Widget build(BuildContext context) {
    if (excluded) return const ToneChip(tone: Tone.neutral, label: 'Excluded', icon: Icons.circle_outlined);
    final tone = score >= 70 ? Tone.info : (score >= 45 ? Tone.accent : Tone.neutral);
    return ToneChip(tone: tone, label: 'Fit ${score.round()}');
  }
}

/// Rounded, softly elevated card used for every section. [icon] adds a tinted icon badge before the title.
class SectionCard extends StatelessWidget {
  const SectionCard({super.key, required this.title, required this.child, this.trailing, this.icon});
  final String title;
  final Widget child;
  final Widget? trailing;
  final IconData? icon;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Container(
      width: double.infinity,
      decoration: BoxDecoration(
        color: c.surface,
        borderRadius: BorderRadius.circular(AppRadius.lg),
        border: Border.all(color: c.border.withValues(alpha: 0.6)),
        boxShadow: softShadow(c),
      ),
      padding: const EdgeInsets.all(AppSpacing.s4 + 2),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Row(children: [
          if (icon != null) ...[IconBadge(icon!), const SizedBox(width: AppSpacing.s3)],
          Expanded(child: Semantics(header: true, child: Text(title, style: Theme.of(context).textTheme.titleMedium))),
          ?trailing,
        ]),
        const SizedBox(height: AppSpacing.s3),
        child,
      ]),
    );
  }
}

/// A small rounded square with a tinted icon — used in cards, menus and list rows.
class IconBadge extends StatelessWidget {
  const IconBadge(this.icon, {super.key, this.tone = Tone.accent, this.size = 38});
  final IconData icon;
  final Tone tone;
  final double size;
  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final (bg, fg) = tone == Tone.accent ? (c.primarySoft, c.primary) : toneColors(c, tone);
    return Container(
      width: size,
      height: size,
      decoration: BoxDecoration(color: bg, borderRadius: BorderRadius.circular(size * 0.32)),
      child: Icon(icon, size: size * 0.52, color: fg),
    );
  }
}

class NoticeBox extends StatelessWidget {
  const NoticeBox({super.key, required this.text, this.tone = Tone.info});
  final String text;
  final Tone tone;
  @override
  Widget build(BuildContext context) {
    final (bg, fg) = toneColors(context.colors, tone);
    final icon = switch (tone) {
      Tone.success => Icons.check_circle_outline_rounded,
      Tone.danger => Icons.error_outline_rounded,
      Tone.warning => Icons.warning_amber_rounded,
      _ => Icons.info_outline_rounded,
    };
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(AppSpacing.s3 + 2),
      decoration: BoxDecoration(color: bg, borderRadius: BorderRadius.circular(AppRadius.md)),
      child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Icon(icon, size: 20, color: fg),
        const SizedBox(width: AppSpacing.s3),
        Expanded(child: Text(text, style: TextStyle(color: fg, height: 1.45))),
      ]),
    );
  }
}

/// Loading / error / stale-cache handling shared by every screen.
class AsyncBody<T> extends StatelessWidget {
  const AsyncBody({super.key, required this.value, required this.builder, required this.onRetry, this.isStale});
  final AsyncValue<T> value;
  final Widget Function(T data) builder;
  final VoidCallback onRetry;
  final bool Function(T data)? isStale;

  @override
  Widget build(BuildContext context) {
    return value.when(
      loading: () => const Align(alignment: Alignment.topCenter, child: SingleChildScrollView(
          physics: NeverScrollableScrollPhysics(), child: SkeletonList())),
      error: (e, _) => Center(
        child: Padding(
          padding: const EdgeInsets.all(AppSpacing.s5),
          child: Column(mainAxisSize: MainAxisSize.min, children: [
            const IconBadge(Icons.cloud_off_rounded, tone: Tone.danger, size: 56),
            const SizedBox(height: AppSpacing.s4),
            NoticeBox(text: e is ApiException ? e.message : 'We couldn’t load this.', tone: Tone.danger),
            const SizedBox(height: AppSpacing.s3),
            OutlinedButton.icon(onPressed: onRetry, icon: const Icon(Icons.refresh_rounded), label: const Text('Try again')),
          ]),
        ),
      ),
      data: (d) => Column(children: [
        if (isStale?.call(d) ?? false)
          const Padding(
            padding: EdgeInsets.fromLTRB(16, 8, 16, 0),
            child: NoticeBox(text: 'Offline — showing saved data. Actions need a connection.', tone: Tone.warning),
          ),
        Expanded(child: builder(d)),
      ]),
    );
  }
}

/// Calm confirmation sheet; primary action at the bottom (§D.3.7).
Future<bool> confirmSheet(BuildContext context,
    {required String title, required String body, required String confirmLabel, bool destructive = false}) async {
  HapticFeedback.lightImpact();
  final result = await showModalBottomSheet<bool>(
    context: context,
    isScrollControlled: true,
    showDragHandle: true,
    builder: (ctx) => SafeArea(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(AppSpacing.s5, 0, AppSpacing.s5, AppSpacing.s5),
        child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Text(title, style: Theme.of(ctx).textTheme.titleLarge),
          const SizedBox(height: AppSpacing.s3),
          Text(body, style: Theme.of(ctx).textTheme.bodyMedium),
          const SizedBox(height: AppSpacing.s5),
          FilledButton(
            style: destructive
                ? FilledButton.styleFrom(backgroundColor: ctx.colors.dangerSoft, foregroundColor: ctx.colors.dangerText)
                : null,
            onPressed: () => Navigator.pop(ctx, true),
            child: Text(confirmLabel),
          ),
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
        ]),
      ),
    ),
  );
  return result ?? false;
}

void showMessage(BuildContext context, String text) =>
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(text)));

String errorText(Object e) => e is ApiException ? e.message : 'Something went wrong. Please try again.';
