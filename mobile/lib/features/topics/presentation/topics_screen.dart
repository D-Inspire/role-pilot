import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/providers.dart';
import '../../../core/status.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/widgets.dart';

class TopicsScreen extends ConsumerWidget {
  const TopicsScreen({super.key});

  Future<void> _act(BuildContext context, WidgetRef ref, Future<void> Function() fn, String ok) async {
    try {
      await fn();
      ref.invalidate(topicsProvider);
      if (context.mounted) showMessage(context, ok);
    } catch (e) {
      if (context.mounted) showMessage(context, errorText(e));
    }
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final api = ref.read(apiClientProvider);
    return Scaffold(
      appBar: AppBar(title: const Text('Topics'), actions: [
        IconButton(
          tooltip: 'Discover topics',
          icon: const Icon(Icons.travel_explore),
          onPressed: () => _act(context, ref, () => api.post<Map<String, dynamic>>('/topics/discover'), 'Discovery finished.'),
        ),
      ]),
      body: RefreshIndicator(
        onRefresh: () async => ref.invalidate(topicsProvider),
        child: AsyncBody(
          value: ref.watch(topicsProvider),
          isStale: (d) => d.stale,
          onRetry: () => ref.invalidate(topicsProvider),
          builder: (res) {
            final topics = res.data.cast<Map>();
            if (topics.isEmpty) {
              return ListView(children: const [
                Padding(padding: EdgeInsets.all(24), child: Text('No topics yet. Approve content pillars on the web, then discover.')),
              ]);
            }
            return ListView.separated(
              padding: const EdgeInsets.all(AppSpacing.s4),
              itemCount: topics.length,
              separatorBuilder: (_, _) => const SizedBox(height: AppSpacing.s3),
              itemBuilder: (_, i) {
                final t = topics[i];
                final id = t['id'];
                return SectionCard(
                  title: '${t['title']}',
                  trailing: ToneChip(tone: Tone.info, label: 'Score ${(t['score'] as num).round()}'),
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text('${t['angle']}'),
                    const SizedBox(height: 4),
                    Text('${t['why_it_matters']}', style: Theme.of(context).textTheme.bodySmall),
                    const SizedBox(height: 8),
                    Wrap(spacing: 6, runSpacing: 6, children: [
                      StatusChip(t['research_status'] == 'candidate' ? 'needs_review' : t['research_status'] as String?),
                      for (final f in (t['risk_flags'] as List).cast<String>()) ToneChip(tone: Tone.warning, label: f.replaceAll('_', ' ')),
                    ]),
                    const SizedBox(height: 8),
                    Wrap(spacing: 8, children: [
                      FilledButton(
                        onPressed: () async {
                          try {
                            final drafts = await api.post<List<dynamic>>('/drafts', data: {'topic_id': id, 'platforms': ['linkedin']});
                            if (context.mounted) context.push('/drafts/${(drafts.first as Map)['id']}');
                          } catch (e) {
                            if (context.mounted) showMessage(context, errorText(e));
                          }
                        },
                        child: const Text('Draft'),
                      ),
                      OutlinedButton(
                          onPressed: () => _act(context, ref,
                              () => api.post<Map<String, dynamic>>('/topics/$id/action', data: {'action': 'save'}), 'Saved.'),
                          child: const Text('Save')),
                      TextButton(
                          onPressed: () => _act(context, ref, () => api.post<List<dynamic>>('/topics/$id/alternatives'),
                              'Alternative angles added.'),
                          child: const Text('Alternatives')),
                      TextButton(
                          onPressed: () => _act(context, ref,
                              () => api.post<Map<String, dynamic>>('/topics/$id/action', data: {'action': 'reject'}), 'Rejected.'),
                          child: const Text('Reject')),
                    ]),
                  ]),
                );
              },
            );
          },
        ),
      ),
    );
  }
}
