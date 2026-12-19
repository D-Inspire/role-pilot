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

final applicantProvider = FutureProvider.autoDispose<ApplicantOut>(
    (ref) async => ApplicantOut.fromJson(await ref.read(apiClientProvider).get<Map<String, dynamic>>('/profile/applicant')));

/// Applicant details (web parity: /applicant). Saved once; fills every application package.
class ApplicantScreen extends ConsumerStatefulWidget {
  const ApplicantScreen({super.key});
  @override
  ConsumerState<ApplicantScreen> createState() => _ApplicantScreenState();
}

class _ApplicantScreenState extends ConsumerState<ApplicantScreen> {
  final Map<String, TextEditingController> _ctrls = {};
  Map<String, String> _saved = {};
  bool _busy = false;

  void _load(ApplicantOut a) {
    _saved = {for (final f in a.fields) f.key: f.value};
    for (final f in a.fields) {
      final c = _ctrls.putIfAbsent(f.key, TextEditingController.new);
      if (c.text != f.value) c.text = f.value;
    }
  }

  List<String> get _changed => [for (final e in _ctrls.entries) if (e.value.text.trim() != (_saved[e.key] ?? '')) e.key];

  Future<void> _save() async {
    setState(() => _busy = true);
    await runAction(context, () async {
      final r = await ref.read(apiClientProvider).put<Map<String, dynamic>>('/profile/applicant',
          data: {'values': {for (final k in _changed) k: _ctrls[k]!.text.trim()}});
      _load(ApplicantOut.fromJson(r));
      ref.invalidate(applicantProvider);
    }, ok: 'Saved. New application packages use these details — choose “Regenerate” on an existing application to refresh it.');
    if (mounted) setState(() => _busy = false);
  }

  @override
  void dispose() {
    for (final c in _ctrls.values) {
      c.dispose();
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: RpAppBar(title: const Text('Applicant details')),
      body: AsyncBody(
        value: ref.watch(applicantProvider),
        onRetry: () => ref.invalidate(applicantProvider),
        builder: (a) {
          if (_saved.isEmpty && _ctrls.isEmpty) _load(a);
          final suggestions = [for (final f in a.fields) if (f.suggestion != null && (_ctrls[f.key]?.text ?? '').isEmpty) f];
          final changed = _changed;
          return ListView(padding: const EdgeInsets.all(AppSpacing.s4), children: [
            Text('Fill these in once. RolePilot uses them to complete your tailored CV, cover letter and application answers — '
                'you still review everything before anything is sent.', style: Theme.of(context).textTheme.bodySmall),
            const SizedBox(height: AppSpacing.s2),
            ToneChip(tone: a.completed >= 8 ? Tone.success : Tone.neutral, label: '${a.completed} of ${a.total} filled'),
            if (suggestions.isNotEmpty) ...[
              const SizedBox(height: AppSpacing.s3),
              NoticeBox(text: 'Found in your CV: ${suggestions.map((f) => f.label).join(', ')}.', tone: Tone.info),
              OutlinedButton(
                onPressed: () => setState(() {
                  for (final f in suggestions) {
                    _ctrls[f.key]!.text = f.suggestion!;
                  }
                }),
                child: const Text('Use details from my CV'),
              ),
            ],
            for (final g in a.groups) ...[
              const SizedBox(height: AppSpacing.s3),
              SectionCard(
                title: g.label,
                child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                  if (g.key == 'application')
                    Text("These answer common declaration questions. They're always shown to you for confirmation before "
                        'submission.', style: Theme.of(context).textTheme.bodySmall),
                  for (final f in a.fields.where((f) => f.group == g.key))
                    Padding(
                      padding: const EdgeInsets.only(top: AppSpacing.s2),
                      child: TextField(
                        controller: _ctrls[f.key],
                        minLines: f.multiline ? 2 : 1,
                        maxLines: f.multiline ? 6 : 1,
                        keyboardType: f.key == 'email'
                            ? TextInputType.emailAddress
                            : f.key == 'phone'
                                ? TextInputType.phone
                                : f.key.endsWith('_url')
                                    ? TextInputType.url
                                    : f.multiline
                                        ? TextInputType.multiline
                                        : TextInputType.text,
                        onChanged: (_) => setState(() {}),
                        decoration: InputDecoration(labelText: f.label, helperText: f.hint.isEmpty ? null : f.hint, helperMaxLines: 2),
                      ),
                    ),
                ]),
              ),
            ],
            const SizedBox(height: AppSpacing.s4),
            FilledButton(onPressed: _busy || changed.isEmpty ? null : _save, child: const Text('Save details')),
            if (changed.isNotEmpty)
              Text('${changed.length} unsaved change${changed.length == 1 ? '' : 's'}', style: Theme.of(context).textTheme.bodySmall),
            TextButton(onPressed: () => context.push('/jobs-preferences'), child: const Text('Upload or replace your CV')),
            Text('Stored encrypted. Only results and credentials you enter here or in your CV ever appear in an application.',
                style: Theme.of(context).textTheme.bodySmall),
          ]);
        },
      ),
    );
  }
}
