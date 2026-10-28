import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_models.g.dart';
import '../../../core/providers.dart';
import '../../../core/status.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/widgets.dart';

/// Shows the parsed action and the server's policy result before anything runs (D.2.2).
class CommandBox extends ConsumerStatefulWidget {
  const CommandBox({super.key, this.onExecuted});
  final VoidCallback? onExecuted;
  @override
  ConsumerState<CommandBox> createState() => _CommandBoxState();
}

class _CommandBoxState extends ConsumerState<CommandBox> {
  final _text = TextEditingController();
  CommandOut? _cmd;
  bool _busy = false;

  Future<void> _call(Future<Map<String, dynamic>> Function() fn) async {
    setState(() => _busy = true);
    try {
      final r = CommandOut.fromJson(await fn());
      setState(() => _cmd = r);
      if (r.status == 'executed') widget.onExecuted?.call();
    } catch (e) {
      if (mounted) showMessage(context, errorText(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final api = ref.read(apiClientProvider);
    final cmd = _cmd;
    final allowed = cmd?.policyResult['allowed'] == true;
    return SectionCard(
      title: 'Tell RolePilot what to do',
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        TextField(
          key: const Key('command-input'),
          controller: _text,
          decoration: const InputDecoration(hintText: 'e.g. Find remote React jobs'),
          onChanged: (_) => setState(() => _cmd = null),
          onSubmitted: (_) => _call(() => api.post<Map<String, dynamic>>('/commands', data: {'text': _text.text})),
        ),
        const SizedBox(height: AppSpacing.s2),
        OutlinedButton(
          onPressed: _busy || _text.text.trim().isEmpty
              ? null
              : () => _call(() => api.post<Map<String, dynamic>>('/commands', data: {'text': _text.text})),
          child: const Text('Interpret'),
        ),
        if (cmd != null) ...[
          const SizedBox(height: AppSpacing.s3),
          Wrap(spacing: 6, runSpacing: 6, children: [
            ToneChip(tone: Tone.accent, label: cmd.parsedIntent.replaceAll('_', ' ')),
            if (cmd.targetJobId != null) ToneChip(tone: Tone.info, label: cmd.targetJobId!),
            if (cmd.confirmationRequired) const ToneChip(tone: Tone.warning, icon: Icons.pan_tool_outlined, label: 'High impact'),
            ToneChip(
                tone: allowed ? Tone.success : Tone.neutral,
                label: allowed ? 'Allowed by policy' : 'Not run: ${cmd.policyResult['reason'] ?? ''}'),
          ]),
          if (cmd.clarificationQuestion != null) ...[
            const SizedBox(height: 8),
            NoticeBox(text: cmd.clarificationQuestion!, tone: Tone.warning),
          ],
          if (cmd.policyResult['note'] != null) Padding(padding: const EdgeInsets.only(top: 8), child: Text('${cmd.policyResult['note']}')),
          if (cmd.status == 'proposed' && allowed)
            Padding(
              padding: const EdgeInsets.only(top: 8),
              child: FilledButton(
                onPressed: _busy ? null : () => _call(() => api.post<Map<String, dynamic>>('/commands/${cmd.commandId}/execute')),
                child: const Text('Run this action'),
              ),
            ),
          if (cmd.status == 'executed') const Padding(padding: EdgeInsets.only(top: 8), child: NoticeBox(text: 'Done.', tone: Tone.success)),
          if (cmd.status == 'rejected')
            Padding(padding: const EdgeInsets.only(top: 8),
                child: NoticeBox(text: '${cmd.result['message'] ?? 'Blocked by policy.'}', tone: Tone.danger)),
        ],
      ]),
    );
  }
}
