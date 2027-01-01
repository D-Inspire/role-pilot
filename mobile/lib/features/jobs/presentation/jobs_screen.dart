import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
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
const _sortLabels = {'score': 'Best fit', 'posted': 'Newest posted', 'first_seen': 'Recently found'};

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

  Future<void> _runSearch() => runAction(context, () async {
        HapticFeedback.mediumImpact();
        final r = await ref.read(apiClientProvider).post<Map<String, dynamic>>('/jobs/search-runs', data: {});
        if (mounted) showMessage(context, 'Searching ${r['sources']} enabled source(s). Results appear as they arrive.');
        await Future<void>.delayed(const Duration(milliseconds: 1500));
        ref.invalidate(jobsProvider);
      });

  /// Sort, eligibility and excluded jobs in one sheet, like a native filter panel.
  Future<void> _filters() async {
    HapticFeedback.selectionClick();
    await showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      builder: (ctx) => StatefulBuilder(builder: (ctx, setSheet) {
        void update(VoidCallback fn) {
          setState(fn);
          setSheet(() {});
        }

        return SafeArea(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(AppSpacing.s5, 0, AppSpacing.s5, AppSpacing.s5),
            child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              Text('Filter jobs', style: Theme.of(ctx).textTheme.titleLarge),
              const SizedBox(height: AppSpacing.s4),
              LabeledDropdown(label: 'Sort', value: _sort, options: _sortLabels,
                  onChanged: (v) => update(() { _sort = v; _page = 1; })),
              const SizedBox(height: AppSpacing.s3),
              LabeledDropdown(label: 'Eligibility', value: _eligibility, options: {'': 'Any', ...eligibilityLabels},
                  onChanged: (v) => update(() { _eligibility = v; _page = 1; })),
              SwitchListTile(
                contentPadding: EdgeInsets.zero,
                title: const Text('Show excluded jobs'),
                value: _showExcluded,
                onChanged: (v) => update(() { _showExcluded = v; _page = 1; }),
              ),
              const SizedBox(height: AppSpacing.s3),
              FilledButton(onPressed: () => Navigator.pop(ctx), child: const Text('Show results')),
            ]),
          ),
        );
      }),
    );
  }

  @override
  Widget build(BuildContext context) {
    final query = _query;
    final c = context.colors;
    return RpTabPage(
      title: 'Jobs',
      subtitle: 'Discover broadly, verify carefully, rank transparently. Nothing is submitted without your confirmation.',
      onRefresh: () async => ref.invalidate(jobsProvider),
      actions: [
        IconButton(tooltip: 'Run search now', icon: const Icon(Icons.radar_rounded), onPressed: _runSearch),
        PopupMenuButton<String>(
          tooltip: 'More',
          icon: const Icon(Icons.more_vert_rounded),
          onSelected: (path) => context.push(path),
          itemBuilder: (_) => const [
            PopupMenuItem(value: '/jobs-preferences', child: Text('Preferences')),
            PopupMenuItem(value: '/jobs-sources', child: Text('Sources')),
            PopupMenuItem(value: '/applications', child: Text('Applications')),
            PopupMenuItem(value: '/jobs-import', child: Text('Apply from link')),
          ],
        ),
      ],
      children: [
        TextField(
          decoration: InputDecoration(
            hintText: 'Search title or employer',
            prefixIcon: const Icon(Icons.search_rounded),
            suffixIcon: IconButton(tooltip: 'Filters', icon: const Icon(Icons.tune_rounded), onPressed: _filters),
            fillColor: c.surface,
            border: OutlineInputBorder(borderRadius: BorderRadius.circular(AppRadius.pill), borderSide: BorderSide.none),
            enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(AppRadius.pill), borderSide: BorderSide.none),
            focusedBorder: OutlineInputBorder(
                borderRadius: BorderRadius.circular(AppRadius.pill), borderSide: BorderSide(color: c.focusRing, width: 2)),
          ),
          textInputAction: TextInputAction.search,
          onTapOutside: (_) => FocusScope.of(context).unfocus(),
          onSubmitted: (v) => setState(() { _q = v.trim(); _page = 1; }),
        ),
        const SizedBox(height: AppSpacing.s3),
        // Quick sort and filter chips; the filter sheet has every option.
        SizedBox(
          height: 40,
          child: ListView(scrollDirection: Axis.horizontal, clipBehavior: Clip.none, children: [
            for (final e in _sortLabels.entries) ...[
              ChoiceChip(
                label: Text(e.value),
                selected: _sort == e.key,
                onSelected: (_) {
                  HapticFeedback.selectionClick();
                  setState(() { _sort = e.key; _page = 1; });
                },
              ),
              const SizedBox(width: AppSpacing.s2),
            ],
            FilterChip(
              label: Text(_eligibility.isEmpty ? 'Any eligibility' : eligibilityLabels[_eligibility] ?? _eligibility),
              selected: _eligibility.isNotEmpty,
              onSelected: (_) => _filters(),
            ),
            const SizedBox(width: AppSpacing.s2),
            FilterChip(
              label: const Text('Excluded'),
              selected: _showExcluded,
              onSelected: (v) {
                HapticFeedback.selectionClick();
                setState(() { _showExcluded = v; _page = 1; });
              },
            ),
          ]),
        ),
        const SizedBox(height: AppSpacing.s3),
        PressableScale(
          onTap: () => context.push('/jobs-import'),
          child: Container(
            padding: const EdgeInsets.all(AppSpacing.s3 + 2),
            decoration: BoxDecoration(color: c.primarySoft, borderRadius: BorderRadius.circular(AppRadius.lg)),
            child: Row(children: [
              Icon(Icons.link_rounded, color: c.primary),
              const SizedBox(width: AppSpacing.s3),
              Expanded(child: Text('Found a job elsewhere? Apply from link',
                  style: TextStyle(color: c.text, fontWeight: FontWeight.w600))),
              Icon(Icons.chevron_right_rounded, color: c.primary),
            ]),
          ),
        ),
        const SizedBox(height: AppSpacing.s3),
        CommandBox(onExecuted: () => ref.invalidate(jobsProvider)),
        const SizedBox(height: AppSpacing.s4),
        ...asyncChildren(
          ref.watch(jobsProvider(query)),
          isStale: (res) => res.stale,
          onRetry: () => ref.invalidate(jobsProvider),
          (res) {
            final list = JobListOut.fromJson(res.data);
            return [
              if (list.items.isEmpty)
                EmptyState(
                  icon: Icons.travel_explore_rounded,
                  title: 'No matches yet',
                  body: 'Set your preferences and run a search. Sources stay off until their terms are reviewed.',
                  action: FilledButton.icon(onPressed: _runSearch, icon: const Icon(Icons.radar_rounded),
                      label: const Text('Run search now')),
                ),
              for (final (i, item) in list.items.indexed) FadeSlideIn(index: i, child: _JobCard(item: item)),
              if (list.total > 0)
                Row(children: [
                  Expanded(child: Text('${list.total} jobs', style: Theme.of(context).textTheme.bodySmall)),
                  IconButton(tooltip: 'Previous page', onPressed: _page <= 1 ? null : () => setState(() => _page--),
                      icon: const Icon(Icons.chevron_left_rounded)),
                  Text('Page $_page'),
                  IconButton(tooltip: 'Next page',
                      onPressed: _page * _pageSize >= list.total ? null : () => setState(() => _page++),
                      icon: const Icon(Icons.chevron_right_rounded)),
                ]),
            ];
          },
        ),
      ],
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
