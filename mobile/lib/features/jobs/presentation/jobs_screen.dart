import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/network/api_models.g.dart';
import '../../../core/providers.dart';
import '../../../core/status.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/app_bar.dart';
import '../../../core/ui/form_helpers.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/ui/motion.dart';
import '../../../core/ui/widgets.dart';
import 'command_box.dart';

const eligibilityLabels = {
  'explicit_worldwide': 'Worldwide (stated)',
  'explicit_regions': 'Regions stated',
  'restricted': 'Restricted',
  'unclear': 'Eligibility unclear',
};

const _pageSize = 25;

/// Remote Jobs (web parity: /jobs) — search, sort, eligibility filter, excluded jobs and paging.
class JobsScreen extends ConsumerStatefulWidget {
  const JobsScreen({super.key});
  @override
  ConsumerState<JobsScreen> createState() => _JobsScreenState();
}

class _JobsScreenState extends ConsumerState<JobsScreen> {
  String _q = '';
  String _sort = 'score';
  String _eligibility = '';
  bool _showExcluded = false;
  int _page = 1;

  String get _query => Uri(queryParameters: {
        'sort': _sort,
        'page': '$_page',
        'page_size': '$_pageSize',
        'include_excluded': '$_showExcluded',
        if (_q.isNotEmpty) 'q': _q,
        if (_eligibility.isNotEmpty) 'eligibility': _eligibility,
      }).query;

  @override
  Widget build(BuildContext context) {
    final query = _query;
    return Scaffold(
      appBar: RpAppBar(title: const Text('Jobs'), actions: [
        PopupMenuButton<String>(
          tooltip: 'More',
          onSelected: (path) => context.push(path),
          itemBuilder: (_) => const [
            PopupMenuItem(value: '/jobs-preferences', child: Text('Preferences')),
            PopupMenuItem(value: '/jobs-sources', child: Text('Sources')),
            PopupMenuItem(value: '/applications', child: Text('Applications')),
            PopupMenuItem(value: '/jobs-import', child: Text('Apply from link')),
          ],
        ),
      ]),
      body: RefreshIndicator(
        onRefresh: () async => ref.invalidate(jobsProvider),
        child: ListView(padding: const EdgeInsets.all(AppSpacing.s4), children: [
          Text('Discover broadly, verify carefully, rank transparently. Nothing is ever submitted without your explicit confirmation.',
              style: Theme.of(context).textTheme.bodySmall),
          const SizedBox(height: AppSpacing.s3),
          FilledButton.icon(
            icon: const Icon(Icons.refresh),
            label: const Text('Run search now'),
            onPressed: () => runAction(context, () async {
              final r = await ref.read(apiClientProvider).post<Map<String, dynamic>>('/jobs/search-runs', data: {});
              if (context.mounted) showMessage(context, 'Searching ${r['sources']} enabled source(s). Results appear as they arrive.');
              await Future<void>.delayed(const Duration(milliseconds: 1500));
              ref.invalidate(jobsProvider);
            }),
          ),
          const SizedBox(height: AppSpacing.s2),
          OutlinedButton.icon(
            icon: const Icon(Icons.link_rounded),
            label: const Text('Apply from link'),
            onPressed: () => context.push('/jobs-import'),
          ),
          const SizedBox(height: AppSpacing.s4),
          CommandBox(onExecuted: () => ref.invalidate(jobsProvider)),
          const SizedBox(height: AppSpacing.s4),
          TextField(
            decoration: const InputDecoration(labelText: 'Search title or employer', prefixIcon: Icon(Icons.search)),
            textInputAction: TextInputAction.search,
            onSubmitted: (v) => setState(() { _q = v.trim(); _page = 1; }),
          ),
          const SizedBox(height: AppSpacing.s3),
          Row(children: [
            Expanded(
              child: LabeledDropdown(label: 'Sort', value: _sort,
                  options: const {'score': 'Best fit', 'posted': 'Newest posted', 'first_seen': 'Recently found'},
                  onChanged: (v) => setState(() { _sort = v; _page = 1; })),
            ),
            const SizedBox(width: AppSpacing.s3),
            Expanded(
              child: LabeledDropdown(label: 'Eligibility', value: _eligibility, options: {'': 'Any', ...eligibilityLabels},
                  onChanged: (v) => setState(() { _eligibility = v; _page = 1; })),
            ),
          ]),
          SwitchListTile(
            contentPadding: EdgeInsets.zero,
            title: const Text('Show excluded jobs'),
            value: _showExcluded,
            onChanged: (v) => setState(() { _showExcluded = v; _page = 1; }),
          ),
          ref.watch(jobsProvider(query)).when(
                loading: () => const Center(child: Padding(padding: EdgeInsets.all(24), child: CircularProgressIndicator())),
                error: (e, _) => NoticeBox(text: errorText(e), tone: Tone.danger),
                data: (res) {
                  final list = JobListOut.fromJson(res.data);
                  return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                    if (res.stale) const NoticeBox(text: 'Offline — showing saved data. Actions need a connection.', tone: Tone.warning),
                    if (list.items.isEmpty)
                      const Text('No matches yet. Set your preferences and run a search. Sources stay off until their terms are reviewed.'),
                    for (final (i, item) in list.items.indexed) FadeSlideIn(index: i, child: _JobCard(item: item)),
                    if (list.total > 0)
                      Row(children: [
                        Expanded(child: Text('${list.total} jobs')),
                        TextButton(onPressed: _page <= 1 ? null : () => setState(() => _page--), child: const Text('Previous')),
                        TextButton(
                            onPressed: _page * _pageSize >= list.total ? null : () => setState(() => _page++),
                            child: const Text('Next')),
                      ]),
                  ]);
                },
              ),
        ]),
      ),
    );
  }
}

class _JobCard extends StatelessWidget {
  const _JobCard({required this.item});
  final JobSummaryOut item;
  @override
  Widget build(BuildContext context) {
    final l = item.listing;
    final m = item.match;
    final c = context.colors;
    return Container(
      margin: const EdgeInsets.only(bottom: AppSpacing.s3),
      decoration: BoxDecoration(
        color: c.surface,
        borderRadius: BorderRadius.circular(AppRadius.lg),
        border: Border.all(color: c.border.withValues(alpha: 0.6)),
        boxShadow: softShadow(c),
      ),
      child: PressableScale(
        onTap: () => context.push('/jobs/${l.id}'),
        child: Padding(
          padding: const EdgeInsets.all(AppSpacing.s4),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              Expanded(child: Text('J-${l.refNumber} · ${l.title}', style: Theme.of(context).textTheme.titleSmall)),
              ScoreChip(m.score, excluded: m.hardExcluded),
            ]),
            const SizedBox(height: 4),
            Text('${l.employerName} · ${l.compensationText ?? 'compensation not stated'} · seen ${fmtDate(l.lastSeenAt)}',
                style: Theme.of(context).textTheme.bodySmall),
            const SizedBox(height: 8),
            Wrap(spacing: 6, runSpacing: 6, children: [
              if (item.isNew) const ToneChip(tone: Tone.info, label: 'New'),
              ToneChip(
                  tone: l.eligibilityStatus == 'unclear' ? Tone.warning : Tone.neutral,
                  label: eligibilityLabels[l.eligibilityStatus] ?? l.eligibilityStatus),
              if (l.verificationStatus == 'unverified') const ToneChip(tone: Tone.warning, icon: Icons.help_outline, label: 'Unverified'),
              if (l.riskLevel != 'low') StatusChip(l.listingStatus == 'blocked_suspected_fraud' ? 'blocked_suspected_fraud' : 'needs_review'),
              if (item.applicationState != null) StatusChip(item.applicationState),
            ]),
            const SizedBox(height: 6),
            Text('“${l.eligibilityText ?? 'location not stated'}”', style: Theme.of(context).textTheme.bodySmall),
            Text(m.explanation, style: Theme.of(context).textTheme.bodySmall),
            if (m.hardExcluded)
              Text('Excluded: ${m.exclusionReasons.join(', ')}', style: TextStyle(color: Theme.of(context).colorScheme.error)),
          ]),
        ),
      ),
    );
  }
}
