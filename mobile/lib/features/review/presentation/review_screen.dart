import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/providers.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/app_bar.dart';
import '../../../core/ui/motion.dart';
import '../../../core/ui/widgets.dart';

/// Unified review queue: drafts awaiting approval + application packages ready for review (D.2.1),
/// split into two segments with live counts.
class ReviewScreen extends ConsumerStatefulWidget {
  const ReviewScreen({super.key});
  @override
  ConsumerState<ReviewScreen> createState() => _ReviewScreenState();
}

class _ReviewScreenState extends ConsumerState<ReviewScreen> {
  int _segment = 0;

  @override
  Widget build(BuildContext context) {
    final value = ref.watch(reviewQueueProvider);
    return RpTabPage(
      title: 'Review',
      subtitle: 'Nothing is published or submitted until you approve it here.',
      onRefresh: () async => ref.invalidate(reviewQueueProvider),
      children: asyncChildren(
        value,
        isStale: (d) => d.stale,
        onRetry: () => ref.invalidate(reviewQueueProvider),
        (res) {
          final drafts = (res.data['drafts'] as List).cast<Map>();
          final apps = (res.data['applications'] as List).cast<Map>();
          return [
            _Segments(
              labels: ['Drafts', 'Applications'],
              counts: [drafts.length, apps.length],
              index: _segment,
              onChanged: (i) => setState(() => _segment = i),
            ),
            const SizedBox(height: AppSpacing.s4),
            AnimatedSwitcher(
              duration: AppMotion.base,
              switchInCurve: Curves.easeOutCubic,
              transitionBuilder: (child, a) => FadeTransition(
                opacity: a,
                child: SlideTransition(position: Tween(begin: const Offset(0, 0.03), end: Offset.zero).animate(a), child: child),
              ),
              child: KeyedSubtree(
                key: ValueKey(_segment),
                child: _segment == 0 ? _drafts(context, drafts) : _apps(context, apps),
              ),
            ),
          ];
        },
      ),
    );
  }

  Widget _drafts(BuildContext context, List<Map> drafts) {
    if (drafts.isEmpty) {
      return const EmptyState(icon: Icons.done_all_rounded, title: 'All caught up', body: 'New drafts will appear here for approval.');
    }
    return Column(children: [
      for (final (i, d) in drafts.indexed)
        FadeSlideIn(
          index: i,
          child: _QueueTile(
            icon: Icons.edit_note_rounded,
            title: '${d['hook']}'.isEmpty ? '${d['content']}' : '${d['hook']}',
            meta: '${d['platform']} · rev ${d['revision_number']}',
            trailing: RiskChip(d['risk_level'] as String?),
            onTap: () => context.push('/drafts/${d['id']}'),
          ),
        ),
    ]);
  }

  Widget _apps(BuildContext context, List<Map> apps) {
    if (apps.isEmpty) {
      return const EmptyState(icon: Icons.assignment_turned_in_rounded, title: 'Nothing to review',
          body: 'Application packages ready for your check show up here.');
    }
    return Column(children: [
      for (final (i, a) in apps.indexed)
        FadeSlideIn(
          index: i,
          child: _QueueTile(
            icon: Icons.assignment_rounded,
            title: '${a['job_ref']} · ${a['title']}',
            meta: '${a['employer']} · ${a['destination_domain'] ?? ''}',
            trailing: StatusChip(a['state'] as String?),
            onTap: () => context.push('/applications/${a['id']}'),
          ),
        ),
    ]);
  }
}

class _QueueTile extends StatelessWidget {
  const _QueueTile({required this.icon, required this.title, required this.meta, required this.trailing, required this.onTap});
  final IconData icon;
  final String title;
  final String meta;
  final Widget trailing;
  final VoidCallback onTap;
  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Padding(
      padding: const EdgeInsets.only(bottom: AppSpacing.s3),
      child: PressableScale(
        onTap: onTap,
        child: Container(
          padding: const EdgeInsets.all(AppSpacing.s4),
          decoration: BoxDecoration(color: c.surface, borderRadius: BorderRadius.circular(AppRadius.lg), boxShadow: softShadow(c)),
          child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
            IconBadge(icon, size: 42),
            const SizedBox(width: AppSpacing.s3),
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(title, maxLines: 2, overflow: TextOverflow.ellipsis, style: Theme.of(context).textTheme.titleSmall),
                const SizedBox(height: AppSpacing.s1),
                Text(meta, maxLines: 1, overflow: TextOverflow.ellipsis, style: Theme.of(context).textTheme.bodySmall),
                const SizedBox(height: AppSpacing.s2),
                trailing,
              ]),
            ),
            Icon(Icons.chevron_right_rounded, color: c.textMuted),
          ]),
        ),
      ),
    );
  }
}

/// A sliding segmented control with count bubbles.
class _Segments extends StatelessWidget {
  const _Segments({required this.labels, required this.counts, required this.index, required this.onChanged});
  final List<String> labels;
  final List<int> counts;
  final int index;
  final ValueChanged<int> onChanged;
  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Container(
      height: 48,
      padding: const EdgeInsets.all(4),
      decoration: BoxDecoration(color: c.surfaceMuted, borderRadius: BorderRadius.circular(AppRadius.pill)),
      child: LayoutBuilder(builder: (context, box) {
        final w = box.maxWidth / labels.length;
        return Stack(children: [
          AnimatedPositioned(
            duration: const Duration(milliseconds: 300),
            curve: Curves.easeOutCubic,
            left: w * index,
            top: 0,
            bottom: 0,
            width: w,
            child: DecoratedBox(
              decoration: BoxDecoration(color: c.surface, borderRadius: BorderRadius.circular(AppRadius.pill), boxShadow: softShadow(c, strength: 2)),
            ),
          ),
          Row(children: [
            for (final (i, label) in labels.indexed)
              Expanded(
                child: Semantics(
                  button: true,
                  selected: i == index,
                  label: '$label, ${counts[i]}',
                  excludeSemantics: true,
                  child: GestureDetector(
                    behavior: HitTestBehavior.opaque,
                    onTap: () {
                      if (i == index) return;
                      HapticFeedback.selectionClick();
                      onChanged(i);
                    },
                    child: Row(mainAxisAlignment: MainAxisAlignment.center, children: [
                      Flexible(
                        child: Text(label, maxLines: 1, overflow: TextOverflow.ellipsis,
                            style: TextStyle(fontWeight: FontWeight.w600, color: i == index ? c.text : c.textMuted)),
                      ),
                      const SizedBox(width: 6),
                      AnimatedContainer(
                        duration: AppMotion.base,
                        padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 1),
                        decoration: BoxDecoration(
                          color: i == index ? c.primary : c.border,
                          borderRadius: BorderRadius.circular(AppRadius.pill),
                        ),
                        child: Text('${counts[i]}', style: TextStyle(
                            fontSize: 11, fontWeight: FontWeight.w700, color: i == index ? c.onPrimary : c.textMuted)),
                      ),
                    ]),
                  ),
                ),
              ),
          ]),
        ]);
      }),
    );
  }
}
