import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/providers.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/app_bar.dart';
import '../../../core/ui/widgets.dart';

/// Unified review queue: drafts awaiting approval + application packages ready for review (D.2.1).
class ReviewScreen extends ConsumerWidget {
  const ReviewScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final value = ref.watch(reviewQueueProvider);
    return Scaffold(
      appBar: RpAppBar(title: const Text('Review')),
      body: RefreshIndicator(
        onRefresh: () async => ref.invalidate(reviewQueueProvider),
        child: AsyncBody(
          value: value,
          isStale: (d) => d.stale,
          onRetry: () => ref.invalidate(reviewQueueProvider),
          builder: (res) {
            final drafts = (res.data['drafts'] as List).cast<Map>();
            final apps = (res.data['applications'] as List).cast<Map>();
            return ListView(padding: const EdgeInsets.all(AppSpacing.s4), children: [
              SectionCard(
                title: 'Drafts awaiting approval (${drafts.length})',
                icon: Icons.edit_note_rounded,
                child: drafts.isEmpty
                    ? const Text('All caught up.')
                    : Column(children: [
                        for (final d in drafts)
                          ListTile(
                            contentPadding: EdgeInsets.zero,
                            title: Text('${d['hook']}'.isEmpty ? '${d['content']}' : '${d['hook']}', maxLines: 2,
                                overflow: TextOverflow.ellipsis),
                            subtitle: Padding(
                              padding: const EdgeInsets.only(top: 4),
                              child: Wrap(spacing: 6, runSpacing: 4, children: [
                                Text('${d['platform']} · rev ${d['revision_number']}'),
                                RiskChip(d['risk_level'] as String?),
                              ]),
                            ),
                            onTap: () => context.push('/drafts/${d['id']}'),
                          ),
                      ]),
              ),
              const SizedBox(height: AppSpacing.s4),
              SectionCard(
                title: 'Applications to review (${apps.length})',
                icon: Icons.assignment_turned_in_rounded,
                child: apps.isEmpty
                    ? const Text('Nothing to review.')
                    : Column(children: [
                        for (final a in apps)
                          ListTile(
                            contentPadding: EdgeInsets.zero,
                            title: Text('${a['job_ref']} · ${a['title']}'),
                            subtitle: Text('${a['employer']} · ${a['destination_domain'] ?? ''}'),
                            trailing: StatusChip(a['state'] as String?),
                            onTap: () => context.push('/applications/${a['id']}'),
                          ),
                      ]),
              ),
            ]);
          },
        ),
      ),
    );
  }
}
