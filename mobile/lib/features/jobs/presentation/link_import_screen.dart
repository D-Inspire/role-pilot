import 'dart:math';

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
import 'jobs_screen.dart' show eligibilityLabels;

const _sourceLabels = {
  'jsonld': "from the page's job data", 'greenhouse': 'from Greenhouse', 'lever': 'from Lever', 'page_meta': 'from the page',
  'page_heading': 'from the page heading', 'page_main': 'from the page', 'page_text': 'from the page',
  'ai_from_page': 'picked out of the page by AI', 'first_line': 'first line of your text',
  'domain': 'guessed from the web address', 'pasted_text': 'your pasted text', 'missing': 'not found',
};
const _editable = {
  'title': 'Job title', 'employer': 'Employer', 'location_text': 'Location / who can apply',
  'employment_type': 'Employment type', 'compensation_text': 'Pay',
};
const _historyLabels = {
  'needs_text': 'Needs the job text', 'imported': 'Saved', 'prepared': 'Application drafted', 'failed': "Couldn't read",
};

final linkHistoryProvider = FutureProvider.autoDispose<List<LinkHistoryOut>>((ref) async {
  final rows = await ref.read(apiClientProvider).get<List<dynamic>>('/jobs/import-link/history');
  return rows.map((e) => LinkHistoryOut.fromJson(Map<String, dynamic>.from(e as Map))).toList();
});

/// Apply from a pasted link (web parity: /jobs/import, LINK-001…009). Also opened from the Android share sheet.
/// Reads the job, lets the user correct it, then drafts the application — the backend never submits from here.
class LinkImportScreen extends ConsumerStatefulWidget {
  const LinkImportScreen({super.key, this.initialUrl, this.initialText});
  final String? initialUrl;
  final String? initialText;
  @override
  ConsumerState<LinkImportScreen> createState() => _LinkImportScreenState();
}

class _LinkImportScreenState extends ConsumerState<LinkImportScreen> {
  late final _url = TextEditingController(text: widget.initialUrl ?? '');
  late final _text = TextEditingController(text: widget.initialText ?? '');
  late bool _showText = (widget.initialText ?? '').isNotEmpty;
  final _edits = <String, TextEditingController>{};
  LinkPreviewOut? _preview;
  bool _ackRisk = false;
  String? _busy;
  String? _error;
  String _key = _newKey();

  static String _newKey() => List.generate(32, (_) => Random.secure().nextInt(16).toRadixString(16)).join();

  @override
  void dispose() {
    _url.dispose();
    _text.dispose();
    for (final c in _edits.values) {
      c.dispose();
    }
    super.dispose();
  }

  String? _original(String key) {
    final f = _preview?.fields;
    return switch (key) {
      'title' => f?.title,
      'employer' => f?.employer,
      'location_text' => f?.locationText,
      'employment_type' => f?.employmentType,
      'compensation_text' => f?.compensationText,
      _ => null,
    };
  }

  Future<void> _read() async {
    setState(() { _busy = 'read'; _error = null; _preview = null; _ackRisk = false; _key = _newKey(); });
    try {
      final r = await ref.read(apiClientProvider).post<Map<String, dynamic>>('/jobs/import-link/preview',
          data: {'url': _url.text.trim(), 'text': _text.text.trim().isEmpty ? null : _text.text.trim()});
      final p = LinkPreviewOut.fromJson(r);
      for (final c in _edits.values) {
        c.dispose();
      }
      _edits
        ..clear()
        ..addAll({for (final k in _editable.keys) k: TextEditingController(text: '')});
      setState(() {
        _preview = p;
        for (final k in _editable.keys) {
          _edits[k]!.text = _original(k) ?? '';
        }
        if (p.status == 'needs_text') _showText = true;
      });
    } catch (e) {
      setState(() => _error = errorText(e));
    } finally {
      if (mounted) setState(() => _busy = null);
    }
  }

  Future<void> _submit({required bool prepare}) async {
    setState(() { _busy = prepare ? 'draft' : 'add'; _error = null; });
    final overrides = <String, String>{
      for (final k in _editable.keys)
        if (_edits[k]!.text.trim().isNotEmpty && _edits[k]!.text.trim() != (_original(k) ?? '')) k: _edits[k]!.text.trim(),
    };
    try {
      final r = await ref.read(apiClientProvider).post<Map<String, dynamic>>('/jobs/import-link',
          data: {
            'url': _url.text.trim(),
            'text': _text.text.trim().isEmpty ? null : _text.text.trim(),
            'overrides': overrides.isEmpty ? null : overrides,
            'prepare': prepare,
            'acknowledge_risk': _ackRisk,
          },
          idempotencyKey: '$_key-${prepare ? 'draft' : 'add'}');
      final out = LinkImportOut.fromJson(r);
      ref.invalidate(linkHistoryProvider);
      if (!mounted) return;
      showMessage(context, out.message);
      context.pushReplacement(out.applicationId != null ? '/applications/${out.applicationId}' : '/jobs/${out.jobId}');
    } catch (e) {
      setState(() => _error = errorText(e));
    } finally {
      if (mounted) setState(() => _busy = null);
    }
  }

  @override
  Widget build(BuildContext context) {
    final p = _preview;
    final ready = p != null && p.status == 'ready' ? p : null;
    return Scaffold(
      appBar: const RpAppBar(title: Text('Apply from link')),
      body: ListView(padding: const EdgeInsets.all(AppSpacing.s4), children: [
        Text('Found a job somewhere else? Paste its link. RolePilot reads it, you check the details, and it drafts a CV and '
            'cover letter for that job. Nothing is sent until you confirm.', style: Theme.of(context).textTheme.bodySmall),
        const SizedBox(height: AppSpacing.s3),
        SectionCard(
          title: '1. Paste the job link',
          icon: Icons.link_rounded,
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            TextField(
              key: const Key('link-url'),
              controller: _url,
              keyboardType: TextInputType.url,
              decoration: const InputDecoration(labelText: 'Job link', hintText: 'https://…',
                  helperText: 'RolePilot only reads public pages.'),
              onChanged: (_) => setState(() => _preview = null),
            ),
            const SizedBox(height: AppSpacing.s3),
            if (_showText)
              TextField(
                key: const Key('link-text'),
                controller: _text,
                minLines: 4,
                maxLines: 10,
                decoration: const InputDecoration(labelText: 'Job text',
                    helperText: 'Copy the whole job description and paste it here.'),
              )
            else
              Align(
                alignment: Alignment.centerLeft,
                child: TextButton(onPressed: () => setState(() => _showText = true),
                    child: const Text('Paste the job text instead')),
              ),
            const SizedBox(height: AppSpacing.s2),
            FilledButton(
              key: const Key('link-read'),
              onPressed: _url.text.trim().isEmpty || _busy != null ? null : _read,
              child: Text(_busy == 'read' ? 'Reading…' : 'Read job'),
            ),
          ]),
        ),
        if (_error != null) ...[const SizedBox(height: AppSpacing.s3), NoticeBox(text: _error!, tone: Tone.danger)],
        if (p != null && p.status == 'needs_text') ...[
          const SizedBox(height: AppSpacing.s3),
          NoticeBox(text: p.message ?? 'Paste the job text.', tone: Tone.warning),
        ],
        if (ready != null) ...[const SizedBox(height: AppSpacing.s4), _review(context, ready)],
        const SizedBox(height: AppSpacing.s4),
        ref.watch(linkHistoryProvider).maybeWhen(
              data: (rows) => rows.isEmpty
                  ? const SizedBox.shrink()
                  : SectionCard(
                      title: "Links you've pasted",
                      child: Column(children: [
                        for (final h in rows)
                          ListTile(
                            contentPadding: EdgeInsets.zero,
                            title: Text(h.title ?? h.url, maxLines: 2, overflow: TextOverflow.ellipsis),
                            subtitle: Text('${h.employer != null ? '${h.employer} · ' : ''}${fmtDate(h.updatedAt)}'),
                            trailing: h.applicationState != null
                                ? StatusChip(h.applicationState)
                                : Text(_historyLabels[h.status] ?? h.status, style: Theme.of(context).textTheme.bodySmall),
                            onTap: h.applicationId != null
                                ? () => context.push('/applications/${h.applicationId}')
                                : h.jobId != null
                                    ? () => context.push('/jobs/${h.jobId}')
                                    : null,
                          ),
                      ]),
                    ),
              orElse: () => const SizedBox.shrink(),
            ),
      ]),
    );
  }

  Widget _review(BuildContext context, LinkPreviewOut p) {
    final f = p.fields!;
    final sources = p.fieldSources ?? const {};
    final flags = p.riskFlags ?? const [];
    final high = p.riskLevel == 'high';
    final existingApp = p.existing?.applicationId;
    final required = p.requirementsRequired ?? const [];
    final preferred = p.requirementsPreferred ?? const [];
    return SectionCard(
      title: '2. Check what RolePilot read',
      icon: Icons.fact_check_outlined,
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Text('Read ${_sourceLabels[p.extractionMethod] ?? p.extractionMethod ?? ''}', style: Theme.of(context).textTheme.bodySmall),
        const SizedBox(height: AppSpacing.s3),
        if (p.message != null) ...[NoticeBox(text: p.message!), const SizedBox(height: AppSpacing.s3)],
        if (p.injectionSuspected ?? false) ...[
          const NoticeBox(
              text: 'This page contains instructions aimed at AI tools. RolePilot treats them as text and ignores them. '
                  'Check the job is genuine before applying.',
              tone: Tone.warning),
          const SizedBox(height: AppSpacing.s3),
        ],
        if (flags.isNotEmpty) ...[
          NoticeBox(
              text: 'Things to check about this listing:\n${flags.map((fl) => '• ${fl['detail'] ?? fl['code']}').join('\n')}',
              tone: high ? Tone.danger : Tone.warning),
          const SizedBox(height: AppSpacing.s3),
        ],
        for (final e in _editable.entries) ...[
          TextField(
            key: Key('link-field-${e.key}'),
            controller: _edits[e.key],
            enabled: p.existing == null,
            decoration: InputDecoration(
              labelText: e.value,
              helperText: _edits[e.key]!.text != (_original(e.key) ?? '')
                  ? 'Your correction'
                  : sources[e.key] != null
                      ? _sourceLabels[sources[e.key]] ?? '${sources[e.key]}'
                      : (_original(e.key) == null ? 'Not stated — add it if you know it' : null),
            ),
            onChanged: (_) => setState(() {}),
          ),
          const SizedBox(height: AppSpacing.s3),
        ],
        Wrap(spacing: AppSpacing.s2, runSpacing: AppSpacing.s2, children: [
          RiskChip(p.riskLevel),
          ToneChip(
              tone: p.eligibilityStatus == 'unclear' ? Tone.warning : Tone.neutral,
              label: eligibilityLabels[p.eligibilityStatus] ?? p.eligibilityStatus ?? ''),
          if (p.remoteStatus != null) ToneChip(tone: Tone.neutral, label: p.remoteStatus!),
        ]),
        const SizedBox(height: AppSpacing.s3),
        Text('Requirements RolePilot will tailor to', style: Theme.of(context).textTheme.titleSmall),
        const SizedBox(height: AppSpacing.s1),
        if (required.isEmpty && preferred.isEmpty)
          const Text('No requirement list found; the full description is used.')
        else ...[
          for (final r in required) Text('• $r'),
          for (final r in preferred) Text('• $r (preferred)', style: Theme.of(context).textTheme.bodySmall),
        ],
        ExpansionTile(
          tilePadding: EdgeInsets.zero,
          title: Text('Description (${f.descriptionChars} characters)'),
          children: [Text(f.descriptionExcerpt, style: Theme.of(context).textTheme.bodySmall)],
        ),
        if (high)
          CheckboxListTile(
            key: const Key('link-ack-risk'),
            contentPadding: EdgeInsets.zero,
            value: _ackRisk,
            onChanged: (v) => setState(() => _ackRisk = v ?? false),
            title: const Text("I've checked this employer independently and still want to draft an application"),
          ),
        const SizedBox(height: AppSpacing.s2),
        if (existingApp != null)
          FilledButton(onPressed: () => context.pushReplacement('/applications/$existingApp'), child: const Text('Open my application'))
        else ...[
          FilledButton(
            key: const Key('link-draft'),
            onPressed: _busy != null || (high && !_ackRisk) ? null : () => _submit(prepare: true),
            child: Text(_busy == 'draft' ? 'Drafting…' : 'Draft my application'),
          ),
          const SizedBox(height: AppSpacing.s2),
          OutlinedButton(
            onPressed: _busy != null ? null : () => _submit(prepare: false),
            child: Text(_busy == 'add' ? 'Saving…' : 'Just save the job'),
          ),
        ],
        const SizedBox(height: AppSpacing.s2),
        Text('Drafting writes a CV and cover letter for this job from your verified details. Nothing is sent to the employer '
            'until you review and confirm it.', style: Theme.of(context).textTheme.bodySmall),
      ]),
    );
  }
}
