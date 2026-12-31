import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../../core/network/api_client.dart';
import '../../../core/network/api_models.g.dart';
import '../../../core/providers.dart';
import '../../../core/status.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/app_bar.dart';
import '../../../core/ui/form_helpers.dart';
import '../../../core/ui/widgets.dart';

const _status = {
  'sent': ('Sent', Tone.success),
  'sending': ('Sending', Tone.info),
  'unclear': ('Check Sent folder', Tone.warning),
  'failed': ('Not sent', Tone.danger),
};

final sentEmailsProvider = FutureProvider.autoDispose.family<List<SentEmailOut>, String?>((ref, appId) async {
  final rows = await ref.read(apiClientProvider).get<List<dynamic>>('/sent-emails',
      query: appId == null ? null : {'application_id': appId});
  return rows.map((e) => SentEmailOut.fromJson(Map<String, dynamic>.from(e as Map))).toList();
});

/// Sent messages (web parity: /applications/sent, MAIL-017/018): every application email sent from your mailbox,
/// exactly as it went out, with the attached CV.
class SentMessagesScreen extends ConsumerWidget {
  const SentMessagesScreen({super.key, this.applicationId});
  final String? applicationId;
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final provider = sentEmailsProvider(applicationId);
    return Scaffold(
      appBar: const RpAppBar(title: Text('Sent messages')),
      body: RefreshIndicator(
        onRefresh: () async => ref.invalidate(provider),
        child: AsyncBody(
          value: ref.watch(provider),
          onRetry: () => ref.invalidate(provider),
          builder: (rows) => ListView(padding: const EdgeInsets.all(AppSpacing.s4), children: [
            Text('Application emails RolePilot sent from your mailbox, exactly as they went out. Replies arrive in your own inbox.',
                style: Theme.of(context).textTheme.bodySmall),
            const SizedBox(height: AppSpacing.s3),
            if (rows.isEmpty)
              const NoticeBox(text: 'No application emails yet. When you send one, the exact message and the attached CV appear here.'),
            for (final m in rows) _SentTile(m: m, onChanged: () => ref.invalidate(provider)),
          ]),
        ),
      ),
    );
  }
}

class _SentTile extends ConsumerStatefulWidget {
  const _SentTile({required this.m, required this.onChanged});
  final SentEmailOut m;
  final VoidCallback onChanged;
  @override
  ConsumerState<_SentTile> createState() => _SentTileState();
}

class _SentTileState extends ConsumerState<_SentTile> {
  String? _body;

  @override
  Widget build(BuildContext context) {
    final m = widget.m;
    final api = ref.read(apiClientProvider);
    final (label, tone) = _status[m.status] ?? (m.status, Tone.info);
    return Padding(
      padding: const EdgeInsets.only(bottom: AppSpacing.s3),
      child: SectionCard(
        title: m.subject,
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Text('${m.employer ?? 'Application'}${m.role != null ? ' · ${m.role}' : ''} · ${fmtDate(m.sentAt ?? m.createdAt)}',
              style: Theme.of(context).textTheme.bodySmall),
          Text('From ${m.fromAddress}\nTo ${m.toAddress}', style: Theme.of(context).textTheme.bodySmall),
          const SizedBox(height: AppSpacing.s2),
          Wrap(spacing: AppSpacing.s2, children: [
            ToneChip(tone: tone, label: label),
            if (m.origin == 'pasted_link') const ToneChip(tone: Tone.neutral, label: 'From a link'),
          ]),
          if (m.error != null && m.status != 'sent') Text(m.error!, style: Theme.of(context).textTheme.bodySmall),
          Wrap(spacing: AppSpacing.s1, children: [
            TextButton(
              key: Key('show-${m.id}'),
              onPressed: () async {
                if (_body != null) return setState(() => _body = null);
                await runAction(context, () async {
                  final d = await api.get<Map<String, dynamic>>('/sent-emails/${m.id}');
                  setState(() => _body = '${d['body']}');
                });
              },
              child: Text(_body == null ? 'Show email' : 'Hide email'),
            ),
            if (m.attachmentSize > 0)
              TextButton(
                onPressed: () => runAction(context, () async {
                  final r = await api.post<Map<String, dynamic>>('/sent-emails/${m.id}/attachment-link');
                  // The short-lived link is the credential, so the phone's browser can save the PDF.
                  await launchUrl(Uri.parse('$apiBaseUrl${r['url']}'), mode: LaunchMode.externalApplication);
                }),
                child: const Text('Download CV'),
              ),
            if (m.applicationId != null)
              TextButton(onPressed: () => context.push('/applications/${m.applicationId}'), child: const Text('Application')),
            if (m.status != 'sending')
              TextButton(
                onPressed: () async {
                  if (!await confirmSheet(context, title: "Delete RolePilot's copy?",
                      body: "The email stays in your mailbox's Sent folder and the application is unchanged.",
                      confirmLabel: 'Delete copy', destructive: true)) {
                    return;
                  }
                  if (!context.mounted) return;
                  if (await runAction(context, () async { await api.delete<Map<String, dynamic>>('/sent-emails/${m.id}'); },
                      ok: 'Deleted.')) {
                    widget.onChanged();
                  }
                },
                child: const Text('Delete copy'),
              ),
          ]),
          if (_body != null) SelectableText(_body!, key: Key('body-${m.id}')),
        ]),
      ),
    );
  }
}
