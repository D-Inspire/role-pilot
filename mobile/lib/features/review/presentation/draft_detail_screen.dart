import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_client.dart';
import '../../../core/network/api_models.g.dart';
import '../../../core/providers.dart';
import '../../../core/status.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/app_bar.dart';
import '../../../core/ui/form_helpers.dart';
import '../../../core/ui/widgets.dart';
import 'post_photo.dart';

final draftProvider = FutureProvider.autoDispose.family<DraftDetailOut, String>((ref, id) async =>
    DraftDetailOut.fromJson(await ref.read(apiClientProvider).get<Map<String, dynamic>>('/drafts/$id')));

final accountsProvider = FutureProvider.autoDispose<List<AccountOut>>((ref) async {
  final r = await ref.read(apiClientProvider).get<Map<String, dynamic>>('/integrations');
  return (r['accounts'] as List).map((a) => AccountOut.fromJson(Map<String, dynamic>.from(a as Map))).toList();
});

/// Draft review and editing (web parity: /studio/[id]).
class DraftDetailScreen extends ConsumerStatefulWidget {
  const DraftDetailScreen({super.key, required this.id});
  final String id;
  @override
  ConsumerState<DraftDetailScreen> createState() => _DraftDetailScreenState();
}

class _DraftDetailScreenState extends ConsumerState<DraftDetailScreen> {
  final _hook = TextEditingController();
  final _body = TextEditingController();
  final _feedback = TextEditingController();
  int? _loadedRevision;
  bool _ack = false;
  bool _busy = false;
  String? _account;
  DateTime? _when;
  List<String> _hookIdeas = const [];

  Future<void> _run(Future<void> Function() fn, String? ok) async {
    setState(() => _busy = true);
    try {
      await fn();
      ref.invalidate(draftProvider(widget.id));
      ref.invalidate(reviewQueueProvider);
      if (mounted && ok != null) showMessage(context, ok);
    } catch (e) {
      if (mounted) showMessage(context, _errorWithFlags(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  String _errorWithFlags(Object e) {
    final flags = e is ApiException ? (e.details['flags'] as List?)?.join(', ') : null;
    return errorText(e) + (flags != null && flags.isNotEmpty ? ' ($flags)' : '');
  }

  Future<void> _approve(DraftDetailOut d) async {
    if (!await ref.read(biometricGateProvider).confirm('Approve this post')) return;
    await _run(() => ref.read(apiClientProvider).post<Map<String, dynamic>>('/drafts/${d.id}/approve',
        data: {'revision': d.revisionNumber, 'acknowledge_risks': _ack, 'connected_account_id': _account},
        idempotent: true), 'Approved revision ${d.revisionNumber}.');
  }

  Future<void> _pickWhen() async {
    final date = await showDatePicker(context: context, firstDate: DateTime.now(), lastDate: DateTime.now().add(const Duration(days: 365)));
    if (date == null || !mounted) return;
    final time = await showTimePicker(context: context, initialTime: TimeOfDay.now());
    if (time == null) return;
    setState(() => _when = DateTime(date.year, date.month, date.day, time.hour, time.minute));
  }

  Future<void> _schedule(DraftDetailOut d) => _run(() async {
        final r = await ref.read(apiClientProvider).post<Map<String, dynamic>>('/drafts/${d.id}/schedule',
            data: {'connected_account_id': _account, 'scheduled_at': _when?.toUtc().toIso8601String()}, idempotent: true);
        final warnings = (r['warnings'] as List? ?? const []).join(' ');
        if (mounted) showMessage(context, warnings.isNotEmpty ? warnings : (_when == null ? 'Publishing now.' : 'Scheduled for ${fmtDate(_when!.toIso8601String())}.'));
      }, null);

  Future<void> _manualCopy(DraftDetailOut d) => runAction(context, () async {
        final r = await ref.read(apiClientProvider).get<Map<String, dynamic>>('/drafts/${d.id}/manual-copy');
        await Clipboard.setData(ClipboardData(text: r['text'] as String));
        if (mounted) {
          showMessage(context, r['image'] != null
              ? 'Copied (photo credit included). Download the photo from its photo page and add it to the post. '
                  'After posting, mark it as published from Published posts.'
              : 'Copied. After posting manually, mark it as published from Published posts.');
        }
      });

  @override
  Widget build(BuildContext context) {
    final value = ref.watch(draftProvider(widget.id));
    final api = ref.read(apiClientProvider);
    return Scaffold(
      appBar: RpAppBar(title: const Text('Draft')),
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
          final dirty = _hook.text != d.hook || _body.text != d.content;
          final accounts = (ref.watch(accountsProvider).valueOrNull ?? const <AccountOut>[])
              .where((a) => a.platform == d.platform && a.status == 'enabled')
              .toList();
          final overLimit = count.isNotEmpty && (count['total'] as num) > (count['limit'] as num) && count['parts'] == 1;
          return ListView(padding: const EdgeInsets.all(AppSpacing.s4), children: [
            Wrap(spacing: 8, runSpacing: 6, children: [
              StatusChip(d.status),
              RiskChip(d.riskLevel),
              ToneChip(tone: Tone.neutral, label: '${d.platform} · ${d.category} · rev ${d.revisionNumber}'),
              if (count.isNotEmpty)
                ToneChip(
                    tone: overLimit ? Tone.danger : Tone.neutral,
                    label: '${count['total']}/${count['limit']} chars${(count['parts'] as num? ?? 1) > 1 ? ' · ${count['parts']} posts' : ''}'),
            ]),
            const SizedBox(height: AppSpacing.s3),
            SectionCard(title: 'Topic & angle', child: Text(d.angle)),
            const SizedBox(height: AppSpacing.s4),
            TextField(controller: _hook, decoration: const InputDecoration(labelText: 'Hook'), maxLines: 2,
                onChanged: (_) => setState(() {})),
            if (_hookIdeas.isNotEmpty) ...[
              const SizedBox(height: AppSpacing.s2),
              Wrap(spacing: 6, runSpacing: 6, children: [
                for (final h in _hookIdeas) ActionChip(label: Text(h), onPressed: () => setState(() => _hook.text = h)),
              ]),
            ],
            const SizedBox(height: AppSpacing.s3),
            TextField(controller: _body, decoration: const InputDecoration(labelText: 'Body'), minLines: 6, maxLines: 16,
                onChanged: (_) => setState(() {})),
            if (d.threadParts.isNotEmpty)
              ExpansionTile(
                tilePadding: EdgeInsets.zero,
                title: Text('Thread preview (${d.threadParts.length})'),
                children: [
                  for (final (i, p) in d.threadParts.indexed)
                    ListTile(contentPadding: EdgeInsets.zero, leading: Text('${i + 1}'), title: Text('$p')),
                ],
              ),
            const SizedBox(height: AppSpacing.s3),
            Wrap(spacing: 8, children: [
              FilledButton.tonal(
                onPressed: _busy || !dirty
                    ? null
                    : () => _run(() => api.patch<Map<String, dynamic>>('/drafts/${d.id}', data: {'hook': _hook.text, 'content': _body.text}),
                        'Saved as a new revision. Any previous approval was invalidated.'),
                child: const Text('Save edits'),
              ),
              TextButton(
                onPressed: () => runAction(context, () async {
                  final r = await api.get<Map<String, dynamic>>('/drafts/${d.id}/hooks');
                  setState(() => _hookIdeas = (r['hooks'] as List).cast<String>());
                }),
                child: const Text('Hook ideas'),
              ),
            ]),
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
                for (final c in checks)
                  Padding(
                    padding: const EdgeInsets.only(top: 6),
                    child: Wrap(spacing: 6, crossAxisAlignment: WrapCrossAlignment.center, children: [
                      ToneChip(
                        tone: switch (c['status']) { 'pass' => Tone.success, 'warn' => Tone.warning, 'fail' => Tone.danger, _ => Tone.neutral },
                        icon: c['status'] == 'pass' ? Icons.check : (c['status'] == 'info' ? Icons.circle_outlined : Icons.warning_amber),
                        label: humanize('${c['check']}'),
                      ),
                      Text('${c['detail']}', style: Theme.of(context).textTheme.bodySmall),
                    ]),
                  ),
              ]),
            ),
            const SizedBox(height: AppSpacing.s4),
            SectionCard(
              title: 'Sources',
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                for (final (i, s) in d.sourceReferences.cast<Map>().indexed)
                  InkWell(
                    onTap: () => openLink(context, '${s['url']}'),
                    child: Padding(
                      padding: const EdgeInsets.symmetric(vertical: 4),
                      child: Text('[${i + 1}] ${s['title']} · ${s['publisher'] ?? ''} · published '
                          '${s['published_at'] != null ? fmtDate(s['published_at'] as String) : 'unknown'}',
                          style: TextStyle(color: Theme.of(context).colorScheme.primary)),
                    ),
                  ),
                if (d.personalReferences.isNotEmpty)
                  Padding(padding: const EdgeInsets.only(top: 8),
                      child: Text('Uses ${d.personalReferences.length} reference(s) from your approved knowledge.')),
              ]),
            ),
            const SizedBox(height: AppSpacing.s4),
            SectionCard(
              title: 'Approval',
              child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                Text('Requirement: ${d.approvalRequirement == 'manual_required' ? 'Your approval' : 'Eligible for auto-publish policy'}'),
                Text('Valid approval: ${d.validApprovalId != null ? 'yes (this revision)' : 'none'}'),
                if (canApprove) ...[
                  if (d.riskLevel != 'low')
                    CheckboxListTile(
                      contentPadding: EdgeInsets.zero,
                      value: _ack,
                      onChanged: (v) => setState(() => _ack = v ?? false),
                      title: const Text('I reviewed the risk flags and sources'),
                    ),
                  FilledButton(onPressed: _busy || dirty ? null : () => _approve(d), child: Text('Approve revision ${d.revisionNumber}')),
                  if (dirty) Text('Save your edits first.', style: Theme.of(context).textTheme.bodySmall),
                  TextButton(
                    onPressed: _busy
                        ? null
                        : () async {
                            if (await confirmSheet(context, title: 'Reject this draft?',
                                body: 'The draft moves to Rejected and any scheduled publication is cancelled. You can regenerate it later.',
                                confirmLabel: 'Reject', destructive: true)) {
                              await _run(() => api.post<Map<String, dynamic>>('/drafts/${d.id}/reject',
                                  data: {'reason': _feedback.text.trim().isEmpty ? null : _feedback.text.trim()}), 'Draft rejected.');
                            }
                          },
                    child: const Text('Reject'),
                  ),
                ],
              ]),
            ),
            const SizedBox(height: AppSpacing.s4),
            SectionCard(
              title: 'Schedule',
              child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                if (accounts.isEmpty)
                  Text('Connect a ${d.platform} account in Connected accounts, or use manual copy below.')
                else ...[
                  LabeledDropdown(
                    label: 'Destination',
                    value: _account ?? '',
                    options: {'': 'Choose account', for (final a in accounts) a.id: '${a.displayName}${a.isSandbox ? ' (sandbox)' : ''}'},
                    onChanged: (v) => setState(() => _account = v.isEmpty ? null : v),
                  ),
                  const SizedBox(height: AppSpacing.s2),
                  Row(children: [
                    Expanded(child: Text(_when == null ? 'When: now' : 'When: ${fmtDate(_when!.toIso8601String())}')),
                    TextButton(onPressed: _pickWhen, child: const Text('Pick time')),
                    if (_when != null) TextButton(onPressed: () => setState(() => _when = null), child: const Text('Now')),
                  ]),
                  FilledButton(
                    onPressed: _busy || _account == null || !['approved', 'scheduled', 'failed'].contains(d.status) ? null : () => _schedule(d),
                    child: Text(_when == null ? 'Publish now' : 'Schedule'),
                  ),
                  if (d.status == 'scheduled')
                    OutlinedButton(
                      onPressed: _busy
                          ? null
                          : () => _run(() => api.post<Map<String, dynamic>>('/drafts/${d.id}/cancel', data: {'scope': 'schedule'}),
                              'Schedule cancelled.'),
                      child: const Text('Cancel schedule'),
                    ),
                ],
                const Divider(),
                TextButton.icon(onPressed: () => _manualCopy(d), icon: const Icon(Icons.copy), label: const Text('Copy for manual posting')),
              ]),
            ),
            const SizedBox(height: AppSpacing.s4),
            SectionCard(
              title: 'Improve',
              child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                TextField(controller: _feedback, maxLines: 3, decoration: const InputDecoration(
                    labelText: 'Feedback for regeneration', helperText: 'e.g. make it more concise, more practical')),
                const SizedBox(height: AppSpacing.s2),
                Wrap(spacing: 8, children: [
                  OutlinedButton(
                    onPressed: _busy
                        ? null
                        : () => _run(() => api.post<Map<String, dynamic>>('/drafts/${d.id}/regenerate',
                            data: {'feedback': _feedback.text.trim().isEmpty ? null : _feedback.text.trim()}), 'Regenerated as a new revision.'),
                    child: const Text('Regenerate'),
                  ),
                  for (final (r, label) in [(5, 'Great'), (3, 'OK'), (1, 'Poor')])
                    TextButton(
                      onPressed: () => _run(() => api.post<Map<String, dynamic>>('/drafts/${d.id}/feedback', data: {'rating': r}),
                          'Thanks — feedback recorded.'),
                      child: Text(label),
                    ),
                ]),
              ]),
            ),
            const SizedBox(height: AppSpacing.s4),
            SectionCard(
              title: 'Publishing history',
              child: (d.jobs ?? const []).isEmpty
                  ? const Text('Not scheduled yet.')
                  : Column(children: [
                      for (final j in d.jobs!)
                        ListTile(
                          contentPadding: EdgeInsets.zero,
                          leading: StatusChip(j.status),
                          title: Text('${j.platform} · ${fmtDate(j.scheduledAt ?? j.createdAt)}'),
                          subtitle: j.lastErrorMessage != null ? Text(j.lastErrorMessage!) : null,
                          trailing: j.externalUrl != null && j.externalUrl!.startsWith('https://')
                              ? TextButton(onPressed: () => openLink(context, j.externalUrl!), child: const Text('View'))
                              : null,
                        ),
                    ]),
            ),
            const SizedBox(height: AppSpacing.s4),
            SectionCard(
              title: 'Revision history',
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                for (final r in d.revisions ?? const <RevisionOut>[])
                  Text('rev ${r.revisionNumber} · ${r.changeSource} · ${fmtDate(r.createdAt)}${r.changeNote != null ? ' — ${r.changeNote}' : ''}'),
              ]),
            ),
          ]);
        },
      ),
    );
  }
}
