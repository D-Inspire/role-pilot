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

final applicationsProvider = FutureProvider.autoDispose<List<ApplicationOut>>((ref) async {
  final r = await ref.read(apiClientProvider).get<List<dynamic>>('/applications');
  return r.map((a) => ApplicationOut.fromJson(Map<String, dynamic>.from(a as Map))).toList();
});

/// Applications (web parity: /applications).
class ApplicationsScreen extends ConsumerWidget {
  const ApplicationsScreen({super.key});
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Scaffold(
      appBar: RpAppBar(title: const Text('Applications')),
      body: RefreshIndicator(
        onRefresh: () async => ref.invalidate(applicationsProvider),
        child: AsyncBody(
          value: ref.watch(applicationsProvider),
          onRetry: () => ref.invalidate(applicationsProvider),
          builder: (apps) => ListView(padding: const EdgeInsets.all(AppSpacing.s4), children: [
            Text('Prepared packages, confirmations and outcomes. Submission always requires your explicit confirmation.',
                style: Theme.of(context).textTheme.bodySmall),
            const SizedBox(height: AppSpacing.s3),
            FilledButton.icon(
              icon: const Icon(Icons.link_rounded),
              label: const Text('Apply from link'),
              onPressed: () => context.push('/jobs-import'),
            ),
            OutlinedButton.icon(
              icon: const Icon(Icons.mark_email_read_outlined),
              label: const Text('Sent messages'),
              onPressed: () => context.push('/applications-sent'),
            ),
            const SizedBox(height: AppSpacing.s3),
            if (apps.isEmpty)
              const NoticeBox(text: 'No applications yet. Prepare one from a job in Jobs, or paste a job link with Apply from link.',
                  tone: Tone.info),
            for (final a in apps)
              ListTile(
                contentPadding: EdgeInsets.zero,
                title: Text(a.destinationDomain ?? 'Application'),
                subtitle: Text('updated ${fmtDate(a.updatedAt)}'
                    '${a.submittedAt != null ? ' · submitted ${fmtDate(a.submittedAt)}' : ''}'
                    '${a.outcomeStatus == 'user_reported' ? ' (reported by you)' : ''}'),
                trailing: Row(mainAxisSize: MainAxisSize.min, children: [
                  if (a.submissionMode == 'email') ...[
                    const ToneChip(tone: Tone.info, label: 'Email'),
                    const SizedBox(width: AppSpacing.s2),
                  ],
                  if (a.origin == 'pasted_link') ...[
                    const ToneChip(tone: Tone.neutral, label: 'From a link'),
                    const SizedBox(width: AppSpacing.s2),
                  ],
                  StatusChip(a.state),
                ]),
                onTap: () => context.push('/applications/${a.id}'),
              ),
          ]),
        ),
      ),
    );
  }
}
