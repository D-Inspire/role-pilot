import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/network/api_models.g.dart';
import '../../../core/providers.dart';
import '../../../core/status.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/app_bar.dart';
import '../../../core/ui/form_helpers.dart';
import '../../../core/ui/widgets.dart';

typedef DraftFilter = ({String status, String platform});

final draftsProvider = FutureProvider.autoDispose.family<List<DraftOut>, DraftFilter>((ref, f) async {
  final r = await ref.read(apiClientProvider).get<List<dynamic>>('/drafts', query: {
    if (f.status.isNotEmpty) 'status': f.status,
    if (f.platform.isNotEmpty) 'platform': f.platform,
  });
  return r.map((d) => DraftOut.fromJson(Map<String, dynamic>.from(d as Map))).toList();
});

/// One draft in a list (web parity: DraftRow).
class DraftTile extends StatelessWidget {
  const DraftTile(this.d, {super.key});
  final DraftOut d;
  @override
  Widget build(BuildContext context) => ListTile(
        contentPadding: EdgeInsets.zero,
        title: Text(d.hook.isNotEmpty ? d.hook : d.content, maxLines: 2, overflow: TextOverflow.ellipsis),
        subtitle: Padding(
          padding: const EdgeInsets.only(top: 4),
          child: Wrap(spacing: 6, runSpacing: 4, crossAxisAlignment: WrapCrossAlignment.center, children: [
            Text('${d.platform} · ${d.category} · rev ${d.revisionNumber} · ${fmtDate(d.updatedAt)} · '
                '${d.image?.status == 'attached' ? 'with photo' : 'text only'}'),
            RiskChip(d.riskLevel),
            StatusChip(d.status),
          ]),
        ),
        onTap: () => context.push('/drafts/${d.id}'),
      );
}

/// Content Studio (web parity: /studio).
class StudioScreen extends ConsumerStatefulWidget {
  const StudioScreen({super.key});
  @override
  ConsumerState<StudioScreen> createState() => _StudioScreenState();
}

class _StudioScreenState extends ConsumerState<StudioScreen> {
  String _status = '';
  String _platform = '';

  @override
  Widget build(BuildContext context) {
    final filter = (status: _status, platform: _platform);
    return Scaffold(
      appBar: RpAppBar(title: const Text('Content Studio')),
      body: RefreshIndicator(
        onRefresh: () async => ref.invalidate(draftsProvider(filter)),
        child: ListView(padding: const EdgeInsets.all(AppSpacing.s4), children: [
          Text('Every draft, with its sources, risk checks and revision history.', style: Theme.of(context).textTheme.bodySmall),
          const SizedBox(height: AppSpacing.s3),
          Row(children: [
            Expanded(
              child: LabeledDropdown(label: 'Status', value: _status, options: {
                '': 'All',
                for (final s in ['needs_review', 'approved', 'scheduled', 'published', 'failed', 'rejected', 'cancelled']) s: humanize(s),
              }, onChanged: (v) => setState(() => _status = v)),
            ),
            const SizedBox(width: AppSpacing.s3),
            Expanded(
              child: LabeledDropdown(label: 'Platform', value: _platform,
                  options: const {'': 'All', 'linkedin': 'LinkedIn', 'facebook': 'Facebook', 'x': 'X'},
                  onChanged: (v) => setState(() => _platform = v)),
            ),
          ]),
          const SizedBox(height: AppSpacing.s3),
          ref.watch(draftsProvider(filter)).when(
                loading: () => const Center(child: CircularProgressIndicator()),
                error: (e, _) => NoticeBox(text: errorText(e), tone: Tone.danger),
                data: (drafts) => drafts.isEmpty
                    ? const Text('No drafts. Pick a topic in Topics to draft posts.')
                    : Column(children: [for (final d in drafts) DraftTile(d)]),
              ),
        ]),
      ),
    );
  }
}
