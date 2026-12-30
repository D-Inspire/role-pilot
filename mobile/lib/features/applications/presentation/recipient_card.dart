import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_models.g.dart';
import '../../../core/providers.dart';
import '../../../core/status.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/widgets.dart';

const _sourceLabels = {'source_field': "the job's apply link", 'extracted': 'found in the job post', 'user': 'entered by you'};

final recipientProvider = FutureProvider.autoDispose.family<RecipientInfoOut, String>((ref, appId) async =>
    RecipientInfoOut.fromJson(
        await ref.read(apiClientProvider).get<Map<String, dynamic>>('/applications/$appId/recipient-candidates')));

Tone _tone(String severity) => switch (severity) { 'high' => Tone.danger, 'info' => Tone.info, _ => Tone.warning };

/// Who this application will be emailed to (web parity: RecipientCard, MAIL-002…004). Addresses are only *found* in
/// the job post by pattern matching; the user always picks or types one. Changing it cancels any confirmation.
class RecipientCard extends ConsumerStatefulWidget {
  const RecipientCard({super.key, required this.appId, this.onChanged});
  final String appId;
  final VoidCallback? onChanged;
  @override
  ConsumerState<RecipientCard> createState() => _RecipientCardState();
}

class _RecipientCardState extends ConsumerState<RecipientCard> {
  final _typed = TextEditingController();
  String? _busy;
  String? _error;

  @override
  void dispose() {
    _typed.dispose();
    super.dispose();
  }

  Future<void> _save(String? email, String label) async {
    setState(() { _busy = label; _error = null; });
    try {
      await ref.read(apiClientProvider).patch<Map<String, dynamic>>('/applications/${widget.appId}/email',
          data: {'recipient_email': email});
      _typed.clear();
      ref.invalidate(recipientProvider(widget.appId));
      widget.onChanged?.call();
    } catch (e) {
      setState(() => _error = errorText(e));
    } finally {
      if (mounted) setState(() => _busy = null);
    }
  }

  List<Widget> _signals(List<RecipientSignalOut> signals) => [
        for (final s in signals) ...[const SizedBox(height: AppSpacing.s2), NoticeBox(text: s.detail, tone: _tone(s.severity))],
      ];

  @override
  Widget build(BuildContext context) {
    final small = Theme.of(context).textTheme.bodySmall;
    return ref.watch(recipientProvider(widget.appId)).maybeWhen(
          orElse: () => const SizedBox.shrink(),
          data: (info) {
            final current = info.recipientEmail;
            final others = info.candidates.where((c) => c.email.toLowerCase() != current?.toLowerCase()).toList();
            return SectionCard(
              title: 'Email this application to',
              icon: Icons.alternate_email_rounded,
              child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                if (current != null) ...[
                  SelectableText(current, key: const Key('recipient-current'), style: const TextStyle(fontWeight: FontWeight.w600)),
                  Text(_sourceLabels[info.recipientSource] ?? info.recipientSource ?? '', style: small),
                  ..._signals(info.signals),
                  if (info.editable)
                    Align(
                      alignment: Alignment.centerLeft,
                      child: TextButton(onPressed: _busy != null ? null : () => _save(null, 'clear'), child: const Text('Remove')),
                    ),
                ] else
                  const Text('No recipient chosen. Pick an address from the job post or type one in.'),
                if (others.isNotEmpty) ...[
                  const SizedBox(height: AppSpacing.s3),
                  Text('Found in the job post', style: Theme.of(context).textTheme.titleSmall),
                  for (final c in others) ...[
                    const SizedBox(height: AppSpacing.s2),
                    Row(children: [
                      Expanded(child: Text(c.email, style: const TextStyle(fontWeight: FontWeight.w500))),
                      if (info.editable)
                        OutlinedButton(
                          key: Key('use-${c.email}'),
                          onPressed: _busy != null ? null : () => _save(c.email, c.email),
                          child: const Text('Use this'),
                        ),
                    ]),
                    if (c.email == info.suggested) const Align(
                        alignment: Alignment.centerLeft, child: ToneChip(tone: Tone.info, label: 'Suggested')),
                    Text(
                        '${c.source == 'source_field' ? "From the job's apply link." : '“${c.excerpt}”'}'
                        '${c.obfuscated ? ' (written in a spam-safe way)' : ''}',
                        style: small),
                    ..._signals(c.signals),
                  ],
                ],
                if (info.editable) ...[
                  const SizedBox(height: AppSpacing.s3),
                  Row(crossAxisAlignment: CrossAxisAlignment.end, children: [
                    Expanded(
                      child: TextField(
                        key: const Key('recipient-typed'),
                        controller: _typed,
                        keyboardType: TextInputType.emailAddress,
                        autocorrect: false,
                        decoration: const InputDecoration(labelText: 'Or type an address', hintText: 'jobs@company.com'),
                        onChanged: (_) => setState(() {}),
                      ),
                    ),
                    const SizedBox(width: AppSpacing.s2),
                    FilledButton(
                      key: const Key('recipient-save'),
                      onPressed: _typed.text.trim().isEmpty || _busy != null ? null : () => _save(_typed.text.trim(), 'typed'),
                      child: const Text('Save'),
                    ),
                  ]),
                ],
                if (_error != null) ...[const SizedBox(height: AppSpacing.s2), NoticeBox(text: _error!, tone: Tone.danger)],
                const SizedBox(height: AppSpacing.s3),
                Text('Nothing is sent yet. Sending from your own connected mailbox comes in a later update; until then, submit '
                    'on the official page. Changing the recipient cancels any pending confirmation.', style: small),
              ]),
            );
          },
        );
  }
}
