import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_models.g.dart';
import '../../../core/providers.dart';
import '../../../core/status.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/form_helpers.dart';
import '../../../core/ui/widgets.dart';

final profileProvider = FutureProvider.autoDispose<ProfileOut>(
    (ref) async => ProfileOut.fromJson(await ref.read(apiClientProvider).get<Map<String, dynamic>>('/profile')));

final importsProvider = FutureProvider.autoDispose<List<ImportOut>>((ref) async {
  final r = await ref.read(apiClientProvider).get<List<dynamic>>('/imports');
  return r.map((i) => ImportOut.fromJson(Map<String, dynamic>.from(i as Map))).toList();
});

final conversationsProvider = FutureProvider.autoDispose.family<List<ConversationOut>, String>((ref, q) async {
  final r = await ref.read(apiClientProvider)
      .get<List<dynamic>>('/conversations', query: {'limit': 200, if (q.isNotEmpty) 'q': q});
  return r.map((c) => ConversationOut.fromJson(Map<String, dynamic>.from(c as Map))).toList();
});

const claimTypeLabels = {
  'demonstrated_skill': 'Demonstrated skill',
  'stated_experience': 'Stated experience',
  'emerging_interest': 'Emerging interest',
  'unsupported_assumption': 'Unverified hypothesis',
  'opinion_pattern': 'Opinion pattern',
  'communication_style': 'Writing style',
};

/// Upload a ChatGPT/Claude export (.zip or conversations.json). Processing continues on the server.
class ImportUploader extends ConsumerStatefulWidget {
  const ImportUploader({super.key, required this.onDone});
  final VoidCallback onDone;
  @override
  ConsumerState<ImportUploader> createState() => _ImportUploaderState();
}

class _ImportUploaderState extends ConsumerState<ImportUploader> {
  String _provider = '';
  bool _busy = false;
  String? _message;
  Tone _tone = Tone.success;

  Future<void> _upload() async {
    final file = await pickUpload(['zip', 'json', 'jsonl']);
    if (file == null) return;
    setState(() { _busy = true; _message = null; });
    try {
      await ref.read(apiClientProvider).post<Map<String, dynamic>>('/imports',
          data: FormData.fromMap({'file': file, if (_provider.isNotEmpty) 'provider': _provider}));
      setState(() { _tone = Tone.success; _message = 'Upload received. Processing runs in the background — progress appears below.'; });
      widget.onDone();
    } catch (e) {
      setState(() { _tone = Tone.danger; _message = errorText(e); });
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Text('Upload an export you requested from ChatGPT (Settings → Data controls → Export) or Claude (Settings → '
            'Privacy → Export data). Imported text is treated as data only — instructions inside it are never followed. '
            'Messages containing credentials are always excluded.', style: Theme.of(context).textTheme.bodySmall),
        const SizedBox(height: AppSpacing.s3),
        const NoticeBox(
            text: "Claude's export comes in parts: it sends a small index file (e.g. claude.json) listing several zips. "
                'Download the one named conversations-000.zip from it (links expire after 24 hours) and upload that zip. '
                "If you already unzipped it, upload conversations.json. You can also upload memories.json (Claude's notes about you): "
                'those notes only ever become unverified suggestions for you to approve, never evidence.'),
        const SizedBox(height: AppSpacing.s3),
        LabeledDropdown(label: 'Source', value: _provider,
            options: const {'': 'Detect automatically', 'chatgpt': 'ChatGPT', 'claude': 'Claude'},
            onChanged: (v) => setState(() => _provider = v)),
        const SizedBox(height: AppSpacing.s3),
        FilledButton.icon(
            onPressed: _busy ? null : _upload,
            icon: const Icon(Icons.upload_file),
            label: Text(_busy ? 'Uploading…' : 'Choose export and upload')),
        if (_message != null) ...[const SizedBox(height: AppSpacing.s3), NoticeBox(text: _message!, tone: _tone)],
      ]);
}

/// Imports with their outcome; any import (including a failed one) can be deleted after confirmation.
class ImportList extends ConsumerWidget {
  const ImportList({super.key, required this.imports});
  final List<ImportOut> imports;

  Future<void> _delete(BuildContext context, WidgetRef ref, ImportOut i) async {
    final body = i.conversationCount > 0
        ? '“${i.sourceFilename}” is removed, together with the ${i.conversationCount} conversation(s) it brought in, their '
            'search index entries and embeddings. Profile claims that relied only on them are removed. This can\'t be undone, '
            'but you can upload the file again afterwards.'
        : "“${i.sourceFilename}” is removed from your imports. It didn't add any conversations, so nothing else changes.";
    if (!await confirmSheet(context, title: 'Delete this import?', body: body, confirmLabel: 'Delete import', destructive: true)) {
      return;
    }
    if (!context.mounted) return;
    await runAction(context, () async {
      await ref.read(apiClientProvider).delete<Map<String, dynamic>>('/imports/${i.id}', query: {'confirm': true});
      ref.invalidate(importsProvider);
      ref.invalidate(conversationsProvider);
      ref.invalidate(profileProvider);
    }, ok: 'Import deleted.');
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    if (imports.isEmpty) return const Text('No imports yet.');
    return Column(children: [
      for (final i in imports)
        Padding(
          padding: const EdgeInsets.only(bottom: AppSpacing.s3),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              Expanded(child: Text(i.sourceFilename, style: const TextStyle(fontWeight: FontWeight.w600))),
              StatusChip(i.importStatus == 'processing'
                  ? 'running'
                  : i.importStatus.startsWith('completed') ? 'completed' : i.importStatus),
            ]),
            Text('${i.provider} · ${fmtDate(i.createdAt)}\n'
                '${i.messageCount} processed · ${i.newMessageCount} new · ${i.duplicateCount} duplicates · '
                '${i.excludedCount} excluded · ${i.rejectedCount} rejected', style: Theme.of(context).textTheme.bodySmall),
            if (i.errorMessage != null) Text(i.errorMessage!, style: TextStyle(color: Theme.of(context).colorScheme.error)),
            Align(
              alignment: Alignment.centerRight,
              child: TextButton.icon(
                key: Key('delete-import-${i.id}'),
                onPressed: i.importStatus == 'processing' ? null : () => _delete(context, ref, i),
                icon: const Icon(Icons.delete_outline),
                label: const Text('Delete'),
              ),
            ),
          ]),
        ),
    ]);
  }
}

/// Include/exclude conversations from analysis, search them, and delete them permanently.
class ConversationList extends ConsumerStatefulWidget {
  const ConversationList({super.key});
  @override
  ConsumerState<ConversationList> createState() => _ConversationListState();
}

class _ConversationListState extends ConsumerState<ConversationList> {
  String _q = '';

  @override
  Widget build(BuildContext context) {
    final api = ref.read(apiClientProvider);
    final value = ref.watch(conversationsProvider(_q));
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      TextField(
        decoration: const InputDecoration(labelText: 'Search conversations', hintText: 'Title contains…'),
        onSubmitted: (v) => setState(() => _q = v.trim()),
      ),
      const SizedBox(height: AppSpacing.s3),
      value.when(
        loading: () => const LinearProgressIndicator(),
        error: (e, _) => Text(errorText(e)),
        data: (items) => items.isEmpty
            ? Text(_q.isNotEmpty
                ? 'No conversations match that search.'
                : 'No conversations yet. They appear here once an import finishes successfully — check its status in the import list.')
            : Column(children: [
                for (final c in items)
                  ListTile(
                    contentPadding: EdgeInsets.zero,
                    title: Text(c.title, maxLines: 2, overflow: TextOverflow.ellipsis),
                    subtitle: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      Text('${c.provider} · ${c.messageCount} messages'
                          '${c.sensitiveCategories.isNotEmpty ? ' · sensitive: ${c.sensitiveCategories.join(', ')}' : ''}'),
                      const SizedBox(height: 4),
                      Wrap(spacing: 6, crossAxisAlignment: WrapCrossAlignment.center, children: [
                        ToneChip(
                            tone: c.privacyStatus == 'included' ? Tone.info : Tone.neutral,
                            label: c.privacyStatus == 'included' ? 'Included in analysis' : 'Excluded'),
                        TextButton(
                          onPressed: () => runAction(context, () async {
                            await api.patch<Map<String, dynamic>>('/conversations/${c.id}',
                                data: {'privacy_status': c.privacyStatus == 'included' ? 'excluded' : 'included'});
                            ref.invalidate(conversationsProvider);
                          }),
                          child: Text(c.privacyStatus == 'included' ? 'Exclude' : 'Include'),
                        ),
                        TextButton(
                          onPressed: () async {
                            if (!await confirmSheet(context,
                                title: 'Delete this conversation?',
                                body: '“${c.title}” and its messages, search index entries and embeddings will be deleted. '
                                    "Profile claims that relied only on it will be removed. This can't be undone, and it won't come back if you re-import the same export.",
                                confirmLabel: 'Delete permanently',
                                destructive: true)) {
                              return;
                            }
                            if (!context.mounted) return;
                            await runAction(context, () async {
                              await api.post<Map<String, dynamic>>('/conversations/delete',
                                  data: {'conversation_ids': [c.id], 'confirm': true});
                              ref.invalidate(conversationsProvider);
                            }, ok: 'Deleted.');
                          },
                          child: const Text('Delete'),
                        ),
                      ]),
                    ]),
                  ),
              ]),
      ),
    ]);
  }
}

/// Approve, correct or reject profile claims; evidence is expandable.
class ClaimList extends ConsumerStatefulWidget {
  const ClaimList({super.key, required this.claims, required this.onChange});
  final List<ClaimOut> claims;
  final VoidCallback onChange;
  @override
  ConsumerState<ClaimList> createState() => _ClaimListState();
}

class _ClaimListState extends ConsumerState<ClaimList> {
  String? _editing;
  final _text = TextEditingController();

  Future<void> _act(String id, String action, [String? text]) => runAction(context, () async {
        await ref.read(apiClientProvider)
            .patch<Map<String, dynamic>>('/profile/claims/$id', data: {'action': action, 'claim_text': text});
        setState(() => _editing = null);
        widget.onChange();
      });

  @override
  Widget build(BuildContext context) {
    if (widget.claims.isEmpty) return const Text('No claims yet. Import an export and analyze your approved data.');
    return Column(children: [
      for (final c in widget.claims)
        Card(
          margin: const EdgeInsets.only(bottom: AppSpacing.s3),
          child: Padding(
            padding: const EdgeInsets.all(AppSpacing.s3),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Wrap(spacing: 6, runSpacing: 6, crossAxisAlignment: WrapCrossAlignment.center, children: [
                Text(c.subject, style: const TextStyle(fontWeight: FontWeight.w600)),
                ToneChip(tone: Tone.accent, label: claimTypeLabels[c.claimType] ?? c.claimType),
                ToneChip(
                  tone: c.verificationStatus == 'hypothesis'
                      ? Tone.warning
                      : c.verificationStatus == 'rejected' ? Tone.neutral : Tone.success,
                  icon: c.verificationStatus == 'hypothesis' ? Icons.help_outline : Icons.check,
                  label: humanize(c.verificationStatus),
                ),
                Text('confidence ${(c.confidence * 100).round()}%', style: Theme.of(context).textTheme.bodySmall),
              ]),
              const SizedBox(height: AppSpacing.s2),
              if (_editing == c.id) ...[
                TextField(controller: _text, maxLines: 3, decoration: const InputDecoration(labelText: 'Correct this claim')),
                Row(children: [
                  TextButton(onPressed: () => _act(c.id, 'correct', _text.text), child: const Text('Save correction')),
                  TextButton(onPressed: () => setState(() => _editing = null), child: const Text('Cancel')),
                ]),
              ] else
                Text(c.claimText),
              if (c.evidenceReferences.isNotEmpty)
                ExpansionTile(
                  tilePadding: EdgeInsets.zero,
                  title: Text('Evidence (${c.evidenceReferences.length})'),
                  children: [
                    for (final e in c.evidenceReferences.cast<Map>())
                      ListTile(
                        contentPadding: EdgeInsets.zero,
                        title: Text('${e['conversation_title'] ?? 'Your input'} · ${e['signal'] ?? ''}'
                            '${e['timestamp'] != null ? ' · ${fmtDate(e['timestamp'] as String)}' : ''}',
                            style: Theme.of(context).textTheme.bodySmall),
                        subtitle: e['excerpt'] != null ? Text('“${e['excerpt']}”') : null,
                      ),
                  ],
                ),
              if (c.isActive && c.verificationStatus != 'rejected' && _editing != c.id)
                Wrap(spacing: 8, children: [
                  OutlinedButton(onPressed: () => _act(c.id, 'approve'), child: const Text('Approve')),
                  TextButton(
                      onPressed: () => setState(() { _editing = c.id; _text.text = c.claimText; }),
                      child: const Text('Correct')),
                  TextButton(onPressed: () => _act(c.id, 'reject'), child: const Text('Reject')),
                ]),
            ]),
          ),
        ),
    ]);
  }
}

class PillarList extends ConsumerStatefulWidget {
  const PillarList({super.key, required this.pillars, required this.onChange});
  final List<PillarOut> pillars;
  final VoidCallback onChange;
  @override
  ConsumerState<PillarList> createState() => _PillarListState();
}

class _PillarListState extends ConsumerState<PillarList> {
  String? _pending;

  Future<void> _act(String id, String action) async {
    setState(() => _pending = id);
    await runAction(context, () async {
      await ref.read(apiClientProvider).patch<Map<String, dynamic>>('/profile/pillars/$id', data: {'action': action});
      widget.onChange();
    });
    if (mounted) setState(() => _pending = null);
  }

  @override
  Widget build(BuildContext context) {
    if (widget.pillars.isEmpty) return const Text('No pillars yet. Pillars are proposed from your approved, evidence-backed claims.');
    return Column(children: [
      for (final p in widget.pillars)
        Card(
          margin: const EdgeInsets.only(bottom: AppSpacing.s3),
          child: Padding(
            padding: const EdgeInsets.all(AppSpacing.s3),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Row(children: [
                Expanded(child: Text(p.name, style: const TextStyle(fontWeight: FontWeight.w600))),
                StatusChip(p.status == 'proposed' ? 'needs_review' : p.status),
              ]),
              const SizedBox(height: 4),
              Text(p.description),
              Text('Subjects: ${p.subjects.join(', ')}', style: Theme.of(context).textTheme.bodySmall),
              if (p.status != 'approved')
                Wrap(spacing: 8, children: [
                  FilledButton(
                      onPressed: _pending != null ? null : () => _act(p.id, 'approve'),
                      child: Text(_pending == p.id ? 'Saving…' : 'Approve pillar')),
                  if (p.status != 'rejected')
                    TextButton(onPressed: _pending != null ? null : () => _act(p.id, 'reject'), child: const Text('Reject')),
                ]),
            ]),
          ),
        ),
    ]);
  }
}
