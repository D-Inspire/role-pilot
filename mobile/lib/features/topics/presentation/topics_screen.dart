import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/providers.dart';
import '../../../core/status.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/app_bar.dart';
import '../../../core/ui/form_helpers.dart';
import '../../../core/ui/motion.dart';
import '../../../core/ui/widgets.dart';

const _componentLabels = {'relevance': 'Relevance', 'usefulness': 'Usefulness', 'timeliness': 'Timeliness',
  'originality': 'Originality', 'discussion': 'Discussion', 'evidence': 'Evidence'};

/// Discover Topics (web parity: /topics).
class TopicsScreen extends ConsumerStatefulWidget {
  const TopicsScreen({super.key});
  @override
  ConsumerState<TopicsScreen> createState() => _TopicsScreenState();
}

class _TopicsScreenState extends ConsumerState<TopicsScreen> {
  String _status = '';
  bool _discovering = false;

  Future<void> _discover() async {
    setState(() => _discovering = true);
    await runAction(context, () async {
      await ref.read(apiClientProvider).post<Map<String, dynamic>>('/topics/discover');
      ref.invalidate(topicsProvider);
    }, ok: 'Discovery finished.');
    if (mounted) setState(() => _discovering = false);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: RpAppBar(title: const Text('Topics'), actions: [
        IconButton(
          tooltip: 'Discover topics',
          icon: _discovering
              ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2))
              : const Icon(Icons.travel_explore),
          onPressed: _discovering ? null : _discover,
        ),
      ]),
      body: RefreshIndicator(
        onRefresh: () async => ref.invalidate(topicsProvider),
        child: ListView(padding: const EdgeInsets.all(AppSpacing.s4), children: [
          Text('Research-backed ideas ranked by relevance to your approved pillars. Scores explain themselves; weak evidence is excluded.',
              style: Theme.of(context).textTheme.bodySmall),
          const SizedBox(height: AppSpacing.s3),
          LabeledDropdown(label: 'Show', value: _status, options: const {
            '': 'Active candidates', 'saved': 'Saved', 'used': 'Used', 'excluded': 'Excluded', 'duplicate': 'Duplicates', 'rejected': 'Rejected',
          }, onChanged: (v) => setState(() => _status = v)),
          const SizedBox(height: AppSpacing.s3),
          ref.watch(topicsProvider(_status)).when(
                loading: () => const Center(child: Padding(padding: EdgeInsets.all(24), child: CircularProgressIndicator())),
                error: (e, _) => NoticeBox(text: errorText(e), tone: Tone.danger),
                data: (res) {
                  final topics = res.data.cast<Map>();
                  return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                    if (res.stale) const NoticeBox(text: 'Offline — showing saved data. Actions need a connection.', tone: Tone.warning),
                    if (topics.isEmpty) const Text('No topics yet. Approve at least one content pillar in My Knowledge, then discover topics.'),
                    for (final (i, t) in topics.indexed) FadeSlideIn(index: i, child: _TopicCard(t: t)),
                  ]);
                },
              ),
        ]),
      ),
    );
  }
}

class _TopicCard extends ConsumerStatefulWidget {
  const _TopicCard({required this.t});
  final Map t;
  @override
  ConsumerState<_TopicCard> createState() => _TopicCardState();
}

class _TopicCardState extends ConsumerState<_TopicCard> {
  List<String> _platforms = ['linkedin'];
  String? _busy;

  Future<void> _act(String label, Future<void> Function() fn, String? ok) async {
    setState(() => _busy = label);
    await runAction(context, () async {
      await fn();
      ref.invalidate(topicsProvider);
    }, ok: ok);
    if (mounted) setState(() => _busy = null);
  }

  @override
  Widget build(BuildContext context) {
    final t = widget.t;
    final id = t['id'];
    final api = ref.read(apiClientProvider);
    final comps = Map<String, dynamic>.from(((t['score_breakdown'] as Map?)?['components'] as Map?) ?? {});
    final flags = [...(t['risk_flags'] as List? ?? []), ...(t['exclusion_reasons'] as List? ?? [])].cast<String>();
    final uncertainty = (t['uncertainty_flags'] as List? ?? []).cast<String>();
    return Padding(
      padding: const EdgeInsets.only(bottom: AppSpacing.s3),
      child: SectionCard(
        title: '${t['title']}',
        icon: Icons.lightbulb_outline_rounded,
        trailing: ToneChip(tone: Tone.info, label: 'Score ${(t['score'] as num).round()}'),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          StatusChip(t['research_status'] == 'candidate' ? 'needs_review' : t['research_status'] as String?),
          const SizedBox(height: 6),
          Text('Angle: ${t['angle']}'),
          const SizedBox(height: 4),
          Text('${t['why_it_matters']}', style: Theme.of(context).textTheme.bodySmall),
          Text('Pillar: ${t['content_pillar']} · Format: ${t['suggested_format']} · Audience: ${t['target_audience']}'
              '${t['publication_date'] != null ? ' · Published ${fmtDate(t['publication_date'] as String).substring(0, 10)}' : ''}'
              '${t['event_date'] != null ? ' · Event ${fmtDate(t['event_date'] as String).substring(0, 10)}' : ''}',
              style: Theme.of(context).textTheme.bodySmall),
          if (flags.isNotEmpty) ...[
            const SizedBox(height: 6),
            Wrap(spacing: 6, runSpacing: 6, children: [
              for (final f in flags) ToneChip(tone: Tone.warning, icon: Icons.warning_amber, label: flagLabels[f] ?? humanize(f)),
            ]),
          ],
          if (uncertainty.isNotEmpty)
            Padding(
              padding: const EdgeInsets.only(top: 6),
              child: Text('Uncertainty: ${uncertainty.join('; ')}', style: Theme.of(context).textTheme.bodySmall),
            ),
          ExpansionTile(
            tilePadding: EdgeInsets.zero,
            title: const Text('Score breakdown & sources'),
            children: [
              Wrap(spacing: 6, runSpacing: 6, children: [
                for (final e in comps.entries) ToneChip(tone: Tone.neutral, label: '${_componentLabels[e.key] ?? e.key}: ${e.value}'),
              ]),
              const SizedBox(height: 6),
              for (final s in (t['source_references'] as List? ?? []).cast<Map>())
                InkWell(
                  onTap: () => openLink(context, '${s['url']}'),
                  child: Padding(
                    padding: const EdgeInsets.symmetric(vertical: 4),
                    child: Text('${s['title']} · ${s['publisher'] ?? ''} · reliability ${s['reliability'] ?? '?'}',
                        style: TextStyle(color: Theme.of(context).colorScheme.primary)),
                  ),
                ),
            ],
          ),
          if (t['research_status'] != 'excluded') ...[
            Wrap(spacing: 6, children: [
              for (final p in ['linkedin', 'facebook', 'x'])
                FilterChip(
                  label: Text(p),
                  selected: _platforms.contains(p),
                  onSelected: (on) => setState(() => _platforms = on ? [..._platforms, p] : _platforms.where((x) => x != p).toList()),
                ),
            ]),
            Wrap(spacing: 8, children: [
              FilledButton(
                onPressed: _busy != null || _platforms.isEmpty
                    ? null
                    : () async {
                        setState(() => _busy = 'draft');
                        await runAction(context, () async {
                          final drafts = await api.post<List<dynamic>>('/drafts', data: {'topic_id': id, 'platforms': _platforms});
                          if (context.mounted) context.push('/drafts/${(drafts.first as Map)['id']}');
                        });
                        if (mounted) setState(() => _busy = null);
                      },
                child: Text(_busy == 'draft' ? 'Drafting…' : 'Draft posts'),
              ),
              OutlinedButton(
                  onPressed: _busy != null ? null : () => _act('save', () => api.post<Map<String, dynamic>>('/topics/$id/action', data: {'action': 'save'}), 'Saved.'),
                  child: const Text('Save')),
              TextButton(
                  onPressed: _busy != null ? null : () => _act('alt', () => api.post<List<dynamic>>('/topics/$id/alternatives'), 'Alternative angles added.'),
                  child: const Text('Alternative angles')),
              TextButton(
                  onPressed: _busy != null ? null : () => _act('reject', () => api.post<Map<String, dynamic>>('/topics/$id/action', data: {'action': 'reject'}), 'Rejected.'),
                  child: const Text('Reject')),
            ]),
          ],
        ]),
      ),
    );
  }
}
