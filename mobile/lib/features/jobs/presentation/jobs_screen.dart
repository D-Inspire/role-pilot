import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/network/api_models.g.dart';
import '../../../core/providers.dart';
import '../../../core/status.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/widgets.dart';
import 'command_box.dart';

const eligibilityLabels = {
  'explicit_worldwide': 'Worldwide (stated)',
  'explicit_regions': 'Regions stated',
  'restricted': 'Restricted',
  'unclear': 'Eligibility unclear',
};

class JobsScreen extends ConsumerWidget {
  const JobsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Scaffold(
      appBar: AppBar(title: const Text('Jobs'), actions: [
        IconButton(
          tooltip: 'Run search now',
          icon: const Icon(Icons.refresh),
          onPressed: () async {
            try {
              final r = await ref.read(apiClientProvider).post<Map<String, dynamic>>('/jobs/search-runs', data: {});
              if (context.mounted) showMessage(context, 'Searching ${r['sources']} enabled source(s).');
              ref.invalidate(jobsProvider);
            } catch (e) {
              if (context.mounted) showMessage(context, errorText(e));
            }
          },
        ),
      ]),
      body: RefreshIndicator(
        onRefresh: () async => ref.invalidate(jobsProvider),
        child: AsyncBody(
          value: ref.watch(jobsProvider),
          isStale: (d) => d.stale,
          onRetry: () => ref.invalidate(jobsProvider),
          builder: (res) {
            final list = JobListOut.fromJson(res.data);
            return ListView(padding: const EdgeInsets.all(AppSpacing.s4), children: [
              CommandBox(onExecuted: () => ref.invalidate(jobsProvider)),
              const SizedBox(height: AppSpacing.s4),
              if (list.items.isEmpty) const Text('No matches yet. Set preferences on the web and run a search.'),
              for (final item in list.items) ...[
                Card(
                  child: InkWell(
                    onTap: () => context.push('/jobs/${item.listing.id}'),
                    child: Padding(
                      padding: const EdgeInsets.all(AppSpacing.s4),
                      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        Row(children: [
                          Expanded(child: Text('J-${item.listing.refNumber} · ${item.listing.title}',
                              style: Theme.of(context).textTheme.titleSmall)),
                          ScoreChip(item.match.score, excluded: item.match.hardExcluded),
                        ]),
                        const SizedBox(height: 4),
                        Text('${item.listing.employerName} · ${item.listing.compensationText ?? 'compensation not stated'}',
                            style: Theme.of(context).textTheme.bodySmall),
                        const SizedBox(height: 8),
                        Wrap(spacing: 6, runSpacing: 6, children: [
                          if (item.isNew) const ToneChip(tone: Tone.info, label: 'New'),
                          ToneChip(
                              tone: item.listing.eligibilityStatus == 'unclear' ? Tone.warning : Tone.neutral,
                              label: eligibilityLabels[item.listing.eligibilityStatus] ?? item.listing.eligibilityStatus),
                          if (item.listing.verificationStatus == 'unverified')
                            const ToneChip(tone: Tone.warning, icon: Icons.help_outline, label: 'Unverified'),
                          if (item.listing.listingStatus == 'blocked_suspected_fraud') const StatusChip('blocked_suspected_fraud'),
                          if (item.applicationState != null) StatusChip(item.applicationState),
                        ]),
                      ]),
                    ),
                  ),
                ),
                const SizedBox(height: AppSpacing.s3),
              ],
            ]);
          },
        ),
      ),
    );
  }
}
