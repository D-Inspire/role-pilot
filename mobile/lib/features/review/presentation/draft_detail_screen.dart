import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_models.g.dart';
import '../../../core/providers.dart';
import '../../../core/status.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/widgets.dart';
import 'post_photo.dart';

final draftProvider = FutureProvider.autoDispose.family<DraftDetailOut, String>((ref, id) async =>
    DraftDetailOut.fromJson(await ref.read(apiClientProvider).get<Map<String, dynamic>>('/drafts/$id')));

final accountsProvider = FutureProvider.autoDispose<List<AccountOut>>((ref) async {
  final r = await ref.read(apiClientProvider).get<Map<String, dynamic>>('/integrations');
  return (r['accounts'] as List).map((a) => AccountOut.fromJson(Map<String, dynamic>.from(a as Map))).toList();
});

class DraftDetailScreen extends ConsumerStatefulWidget {
  const DraftDetailScreen({super.key, required this.id});
  final String id;
  @override
  ConsumerState<DraftDetailScreen> createState() => _DraftDetailScreenState();
}

class _DraftDetailScreenState extends ConsumerState<DraftDetailScreen> {
  final _hook = TextEditingController();
  final _body = TextEditingController();
  int? _loadedRevision;
  bool _ack = false;
  bool _busy = false;

  Future<void> _run(Future<void> Function() fn, String ok) async {
    setState(() => _busy = true);
    try {
      await fn();
      ref.invalidate(draftProvider(widget.id));
      ref.invalidate(reviewQueueProvider);
      if (mounted) showMessage(context, ok);
    } catch (e) {
      if (mounted) showMessage(context, errorText(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _approve(DraftDetailOut d) async {
    if (!await ref.read(biometricGateProvider).confirm('Approve this post')) return;
    await _run(() => ref.read(apiClientProvider).post<Map<String, dynamic>>('/drafts/${d.id}/approve',
        data: {'revision': d.revisionNumber, 'acknowledge_risks': _ack}, idempotent: true), 'Approved revision ${d.revisionNumber}.');
  }

  Future<void> _schedule(DraftDetailOut d) async {
    final accounts = (await ref.read(accountsProvider.future)).where((a) => a.platform == d.platform && a.status == 'enabled').toList();
    if (!mounted) return;
    if (accounts.isEmpty) return showMessage(context, 'Connect a ${d.platform} account on the web app first.');
    final date = await showDatePicker(context: context, firstDate: DateTime.now(), lastDate: DateTime.now().add(const Duration(days: 365)));
    if (date == null || !mounted) return;
    final time = await showTimePicker(context: context, initialTime: TimeOfDay.now());
    if (time == null) return;
    final when = DateTime(date.year, date.month, date.day, time.hour, time.minute);
    await _run(() => ref.read(apiClientProvider).post<Map<String, dynamic>>('/drafts/${d.id}/schedule',
        data: {'connected_account_id': accounts.first.id, 'scheduled_at': when.toUtc().toIso8601String()}, idempotent: true),
        'Scheduled for ${when.toLocal()}.');
  }

  @override
  Widget build(BuildContext context) {
    final value = ref.watch(draftProvider(widget.id));
    return Scaffold(
      appBar: AppBar(title: const Text('Draft')),
      body: AsyncBody(
        value: value,
        onRetry: () => ref.invalidate(draftProvider(widget.id)),
        builder: (d) {
          if (_loadedRevision != d.revisionNumber) {
            _hook.text = d.hook;
            _body.text = d.content;
            _loadedRevision = d.revisionNumber;
          }
          final count = d.characterCount ?? const {};
          final checks = d.verificationResults.cast<Map>();
          final flags = d.riskFlags.cast<String>();
          final canApprove = ['draft', 'needs_review', 'failed'].contains(d.status);
          return ListView(padding: const EdgeInsets.all(AppSpacing.s4), children: [
            Wrap(spacing: 8, runSpacing: 6, children: [
              StatusChip(d.status),
              RiskChip(d.riskLevel),
              ToneChip(tone: Tone.neutral, label: '${d.platform} · rev ${d.revisionNumber}'),
              if (count.isNotEmpty) ToneChip(tone: Tone.neutral, label: '${count['total']}/${count['limit']} chars'),
            ]),
            const SizedBox(height: AppSpacing.s3),
            Text(d.angle, style: Theme.of(context).textTheme.bodySmall),
            const SizedBox(height: AppSpacing.s4),
            TextField(controller: _hook, decoration: const InputDecoration(labelText: 'Hook'), maxLines: 2),
            const SizedBox(height: AppSpacing.s3),
            TextField(controller: _body, decoration: const InputDecoration(labelText: 'Body'), minLines: 6, maxLines: 16),
            const SizedBox(height: AppSpacing.s3),
            OutlinedButton(
              onPressed: _busy || (_hook.text == d.hook && _body.text == d.content)
                  ? null
                  : () => _run(() => ref.read(apiClientProvider).patch<Map<String, dynamic>>('/drafts/${d.id}',
                      data: {'hook': _hook.text, 'content': _body.text}), 'Saved. Earlier approvals no longer apply.'),
              child: const Text('Save edits'),
            ),
            const SizedBox(height: AppSpacing.s4),
            PostPhotoCard(
              draftId: d.id,
              image: d.image,
              editable: !['published', 'publishing'].contains(d.status),
              onChanged: (action, message) => _run(action, message),
            ),
            const SizedBox(height: AppSpacing.s4),
            SectionCard(
              title: 'Checks',
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                if (flags.isNotEmpty)
                  Wrap(spacing: 6, runSpacing: 6, children: [
                    for (final f in flags) ToneChip(tone: Tone.warning, icon: Icons.warning_amber, label: flagLabels[f] ?? f),
                  ]),
                const SizedBox(height: AppSpacing.s2),
                for (final c in checks.where((c) => c['status'] != 'pass' && c['status'] != 'info'))
                  Padding(padding: const EdgeInsets.only(top: 4), child: Text('• ${c['check']}: ${c['detail']}')),
              ]),
            ),
            const SizedBox(height: AppSpacing.s4),
            SectionCard(
              title: 'Sources',
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                for (final (i, s) in d.sourceReferences.cast<Map>().indexed) Text('[${i + 1}] ${s['title']} — ${s['publisher'] ?? ''}'),
                if (d.personalReferences.isNotEmpty)
                  Padding(padding: const EdgeInsets.only(top: 8),
                      child: Text('Uses ${d.personalReferences.length} reference(s) from your approved knowledge.')),
              ]),
            ),
            const SizedBox(height: AppSpacing.s4),
            if (canApprove) ...[
              if (d.riskLevel != 'low')
                CheckboxListTile(
                  contentPadding: EdgeInsets.zero,
                  value: _ack,
                  onChanged: (v) => setState(() => _ack = v ?? false),
                  title: const Text('I reviewed the risk flags and sources'),
                ),
              FilledButton(onPressed: _busy ? null : () => _approve(d), child: Text('Approve revision ${d.revisionNumber}')),
              TextButton(
                onPressed: _busy
                    ? null
                    : () async {
                        if (await confirmSheet(context, title: 'Reject this draft?', body: 'Scheduled publication is cancelled.',
                            confirmLabel: 'Reject', destructive: true)) {
                          await _run(() => ref.read(apiClientProvider).post<Map<String, dynamic>>('/drafts/${d.id}/reject', data: {}),
                              'Rejected.');
                        }
                      },
                child: const Text('Reject'),
              ),
            ],
            if (['approved', 'failed'].contains(d.status))
              OutlinedButton(onPressed: _busy ? null : () => _schedule(d), child: const Text('Schedule')),
            if (d.status == 'scheduled')
              OutlinedButton(
                  onPressed: _busy
                      ? null
                      : () => _run(() => ref.read(apiClientProvider).post<Map<String, dynamic>>('/drafts/${d.id}/cancel',
                          data: {'scope': 'schedule'}), 'Schedule cancelled.'),
                  child: const Text('Cancel schedule')),
          ]);
        },
      ),
    );
  }
}
