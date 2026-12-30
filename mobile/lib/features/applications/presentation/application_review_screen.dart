import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/network/api_client.dart';
import '../../../core/network/api_models.g.dart';
import '../../../core/providers.dart';
import '../../../core/security/secure_screen.dart';
import '../../../core/status.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/app_bar.dart';
import '../../../core/ui/form_helpers.dart';
import '../../../core/ui/widgets.dart';
import '../../jobs/presentation/job_detail_screen.dart';
import 'document_preview.dart';
import 'email_card.dart';
import 'export_panel.dart';
import 'recipient_card.dart';

const _tailoringPending = 'AI tailoring in progress';

final applicationProvider = FutureProvider.autoDispose.family<ApplicationDetailOut, String>((ref, id) async =>
    ApplicationDetailOut.fromJson(await ref.read(apiClientProvider).get<Map<String, dynamic>>('/applications/$id')));

/// Application review + full-package confirmation (MOB-003). Screenshots are blocked here (MOB-012).
/// The app never decides whether a confirmation is valid — the server re-checks job, destination,
/// package hash, attachments and expiry, and the reason for any rejection is shown as-is (MOB-008).
class ApplicationReviewScreen extends ConsumerStatefulWidget {
  const ApplicationReviewScreen({super.key, required this.id});
  final String id;
  @override
  ConsumerState<ApplicationReviewScreen> createState() => _ApplicationReviewScreenState();
}

class _ApplicationReviewScreenState extends ConsumerState<ApplicationReviewScreen> {
  Map<String, dynamic>? _summary;
  bool _reviewed = false;
  bool _ack = false;
  bool _busy = false;
  String? _error;
  int? _loadedRevision;
  int _emailVersion = 0; // remounts the email card when the recipient changes
  bool _editing = false;
  Timer? _poll;
  final _resume = TextEditingController();
  final _cover = TextEditingController();
  final _reference = TextEditingController();
  List<({Map<String, dynamic> map, TextEditingController ctrl})> _answers = [];

  Future<void> _requestConfirmation() async {
    setState(() { _busy = true; _error = null; });
    try {
      final s = await ref.read(apiClientProvider).post<Map<String, dynamic>>('/applications/${widget.id}/request-confirmation');
      setState(() { _summary = s; _reviewed = false; _ack = (s['warnings'] as List).isEmpty; });
    } catch (e) {
      setState(() => _error = errorText(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _confirm() async {
    final s = _summary!;
    final byEmail = s['submission_mode'] == 'email';
    if (!await ref.read(biometricGateProvider).confirm(byEmail ? 'Confirm and send application email' : 'Confirm application submission')) {
      return;
    }
    setState(() { _busy = true; _error = null; });
    try {
      final r = await ref.read(apiClientProvider).post<Map<String, dynamic>>(
        '/applications/${widget.id}/confirm-submit',
        data: {
          'confirmation_id': s['confirmation_id'], 'challenge': s['challenge'], 'job_id': s['job_id'],
          'package_hash': s['package_hash'], 'destination_domain': s['destination_domain'],
          'attachments_hash': s['attachments_hash'], 'acknowledge_warnings': _ack,
        },
        idempotencyKey: 'confirm-${s['confirmation_id']}',
      );
      setState(() => _summary = null);
      ref.invalidate(applicationProvider(widget.id));
      ref.invalidate(reviewQueueProvider);
      if (mounted) showMessage(context, '${r['message'] ?? 'Confirmed.'}');
    } catch (e) {
      // Stale / mismatched / expired confirmations are rejected by the server: show why and require re-review.
      setState(() { _error = errorText(e); _summary = null; });
      ref.invalidate(applicationProvider(widget.id));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return SecureScreen(
      child: Scaffold(
        appBar: RpAppBar(title: Text(_summary == null ? 'Application' : 'Final review')),
        body: AsyncBody(
          value: ref.watch(applicationProvider(widget.id)),
          onRetry: () => ref.invalidate(applicationProvider(widget.id)),
          builder: (app) => _summary != null ? _confirmView(context, _summary!) : _packageView(context, app),
        ),
      ),
    );
  }

  void _load(PackageOut pkg) {
    if (_loadedRevision == pkg.revision) return;
    _loadedRevision = pkg.revision;
    _resume.text = pkg.resumeText;
    _cover.text = pkg.coverLetterText;
    _answers = [
      for (final a in pkg.answersJson.cast<Map>())
        (map: Map<String, dynamic>.from(a), ctrl: TextEditingController(text: '${a['answer'] ?? ''}')),
    ];
  }

  bool _dirty(PackageOut pkg) =>
      _resume.text != pkg.resumeText ||
      _cover.text != pkg.coverLetterText ||
      _answers.any((a) => a.ctrl.text != '${a.map['answer'] ?? ''}');

  Future<void> _act(Future<void> Function() fn, String? ok) async {
    setState(() { _busy = true; _error = null; });
    try {
      await fn();
      ref.invalidate(applicationProvider(widget.id));
      ref.invalidate(reviewQueueProvider);
      if (mounted && ok != null) showMessage(context, ok);
    } catch (e) {
      final items = e is ApiException ? (e.details['blocking_items'] as List?)?.cast<String>() : null;
      setState(() => _error = errorText(e) + (items != null && items.isNotEmpty ? '\n• ${items.join('\n• ')}' : ''));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  void dispose() {
    _poll?.cancel();
    super.dispose();
  }

  Widget _packageView(BuildContext context, ApplicationDetailOut app) {
    final pkg = app.package;
    final tailoring = pkg?.generationNotes == _tailoringPending;
    if (tailoring && !(_poll?.isActive ?? false)) {
      // AI polish runs in the background after preparing; refresh until the tailored revision lands.
      _poll = Timer(const Duration(seconds: 4), () { if (mounted) ref.invalidate(applicationProvider(widget.id)); });
    }
    final l = app.listing;
    final api = ref.read(apiClientProvider);
    if (pkg != null) _load(pkg);
    final dirty = pkg != null && _dirty(pkg);
    // Distinct keys reset scroll so errors returned by the server are visible at the top.
    return ListView(key: const ValueKey('package-view'), padding: const EdgeInsets.all(AppSpacing.s4), children: [
      if (l != null) Text('J-${l.refNumber} · ${l.title}', style: Theme.of(context).textTheme.titleLarge),
      Text('${l?.employerName ?? ''} · destination ${app.destinationDomain ?? 'unknown'}'),
      const SizedBox(height: 8),
      StatusChip(app.state),
      if (_error != null) ...[const SizedBox(height: 12), NoticeBox(text: _error!, tone: Tone.danger)],
      if (app.state == 'needs_user_action') ...[
        const SizedBox(height: 12),
        NoticeBox(text: app.requiredUserAction ?? 'Your action is needed.', tone: Tone.warning),
        if (app.submissionMode == 'manual_handoff' && app.destinationUrl != null) ...[
          const SizedBox(height: 8),
          Text('Official page: ${app.destinationDomain}'),
          OutlinedButton(onPressed: () => openOfficialPage(context, app.destinationUrl!), child: const Text('Open official application page')),
          TextField(controller: _reference, decoration: const InputDecoration(labelText: 'Confirmation reference (optional)')),
          const SizedBox(height: 8),
          FilledButton(
            onPressed: _busy
                ? null
                : () => _act(() => api.post<Map<String, dynamic>>('/applications/${widget.id}/mark-submitted',
                    data: {'reference': _reference.text.trim().isEmpty ? null : _reference.text.trim()}), 'Recorded as submitted by you.'),
            child: const Text('I submitted it'),
          ),
        ],
      ],
      if (app.submissionMode == 'email' && app.state == 'ready_for_review' && (app.lastErrorCode ?? '').startsWith('email_')) ...[
        const SizedBox(height: 12),
        NoticeBox(text: app.lastErrorMessage ?? "Your application email wasn't sent.", tone: Tone.warning),
      ],
      if (app.state == 'outcome_unknown' && app.submissionMode != 'email') ...[
        const SizedBox(height: 12),
        const NoticeBox(text: "We don't know yet whether this went through.", tone: Tone.warning),
        OutlinedButton(
          onPressed: _busy ? null : () => _act(() => api.post<Map<String, dynamic>>('/applications/${widget.id}/reconcile'), null),
          child: const Text('Check status'),
        ),
      ],
      if (pkg != null) ...[
        const SizedBox(height: AppSpacing.s4),
        SectionCard(
          title: 'Package · revision ${pkg.revision}',
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Text('Tailored to this job from your CV and applicant details'
                '${pkg.generationNotes?.startsWith('Tailored with') == true ? ' with AI assistance' : ''}. RolePilot never invents '
                'employers, dates, credentials, years of experience or results — review everything and edit freely before you submit.',
                style: Theme.of(context).textTheme.bodySmall),
            if (tailoring) ...[
              const SizedBox(height: AppSpacing.s2),
              const NoticeBox(text: 'AI is tailoring this package to the job — the polished version replaces this one in a '
                  'moment. Wait before editing.', tone: Tone.info),
            ],
            if (pkg.generationNotes?.startsWith('AI tailoring unavailable') == true) ...[
              const SizedBox(height: AppSpacing.s2),
              const NoticeBox(text: "The AI couldn't tailor this package right now, so this is the standard version. "
                  'Try “Regenerate” later.', tone: Tone.warning),
            ],
            const SizedBox(height: AppSpacing.s2),
            SegmentedButton<bool>(
              segments: const [
                ButtonSegment(value: false, label: Text('Preview'), icon: Icon(Icons.visibility_outlined)),
                ButtonSegment(value: true, label: Text('Edit'), icon: Icon(Icons.edit_outlined)),
              ],
              selected: {_editing},
              onSelectionChanged: (v) => setState(() => _editing = v.first),
            ),
            const SizedBox(height: AppSpacing.s3),
            if (_editing) ...[
              TextField(controller: _resume, minLines: 6, maxLines: 20, onChanged: (_) => setState(() {}),
                  decoration: const InputDecoration(labelText: 'CV variant')),
              const SizedBox(height: AppSpacing.s3),
              TextField(controller: _cover, minLines: 6, maxLines: 20, onChanged: (_) => setState(() {}),
                  decoration: const InputDecoration(labelText: 'Cover letter')),
            ] else ...[
              Text('CV variant', style: Theme.of(context).textTheme.titleSmall),
              const SizedBox(height: AppSpacing.s2),
              DocumentPreview(text: _resume.text),
              const SizedBox(height: AppSpacing.s3),
              Text('Cover letter', style: Theme.of(context).textTheme.titleSmall),
              const SizedBox(height: AppSpacing.s2),
              DocumentPreview(text: _cover.text),
            ],
            const SizedBox(height: AppSpacing.s3),
            Text('Answers', style: Theme.of(context).textTheme.titleSmall),
            for (final a in _answers)
              Padding(
                padding: const EdgeInsets.only(top: AppSpacing.s2),
                child: TextField(
                  controller: a.ctrl,
                  minLines: 1,
                  maxLines: 4,
                  onChanged: (_) => setState(() {}),
                  decoration: InputDecoration(
                    labelText: '${a.map['question']}${a.map['required'] == true ? ' (required)' : ''}',
                    helperText: a.map['sensitive'] == true
                        ? 'Declaration — never auto-answered. Answer only with what is true for you.'
                        : a.map['note'] as String?,
                    helperMaxLines: 3,
                  ),
                ),
              ),
            const SizedBox(height: AppSpacing.s3),
            Wrap(spacing: 8, children: [
              FilledButton.tonal(
                onPressed: _busy || !dirty
                    ? null
                    : () => _act(() => api.patch<Map<String, dynamic>>('/applications/${widget.id}/package', data: {
                          'cover_letter_text': _cover.text,
                          'resume_text': _resume.text,
                          'answers': [for (final a in _answers) {'question': a.map['question'], 'answer': a.ctrl.text}],
                        }), 'Saved a new revision. Any earlier confirmation is no longer valid.'),
                child: const Text('Save revision'),
              ),
              OutlinedButton(
                onPressed: _busy
                    ? null
                    : () => _act(() => api.patch<Map<String, dynamic>>('/applications/${widget.id}/package',
                        data: {'instruction': 'make the cover letter more concise'}), 'Cover letter shortened.'),
                child: const Text('Make cover letter concise'),
              ),
              OutlinedButton(
                onPressed: _busy || const ['submitting', 'submitted', 'outcome_unknown', 'archived'].contains(app.state)
                    ? null
                    : () => _act(() => api.post<Map<String, dynamic>>('/applications/${widget.id}/regenerate'),
                        'Regenerated from your latest CV and applicant details. Any earlier confirmation is no longer valid.'),
                child: const Text('Regenerate with my latest details'),
              ),
            ]),
          ]),
        ),
        const SizedBox(height: AppSpacing.s3),
        RecipientCard(appId: widget.id, onChanged: () {
          ref.invalidate(applicationProvider(widget.id));
          setState(() => _emailVersion++);
        }),
        const SizedBox(height: AppSpacing.s3),
        EmailCard(
          key: ValueKey('email-$_emailVersion'),
          appId: widget.id,
          state: app.state,
          mode: app.submissionMode,
          requiredAction: app.requiredUserAction,
          onChanged: () => ref.invalidate(applicationProvider(widget.id)),
        ),
        const SizedBox(height: AppSpacing.s3),
        ExportPanel(
          appId: widget.id,
          coverLetter: pkg.coverLetterText,
          resume: pkg.resumeText,
          dirty: dirty,
          answers: [
            for (final a in pkg.answersJson.cast<Map>()) (question: '${a['question']}', answer: '${a['answer'] ?? ''}'),
          ],
        ),
        const SizedBox(height: AppSpacing.s3),
        SectionCard(
          title: 'Requirements vs. your evidence',
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            for (final r in pkg.requirementMatrixJson.cast<Map>())
              Padding(
                padding: const EdgeInsets.only(bottom: 6),
                child: Wrap(spacing: 6, crossAxisAlignment: WrapCrossAlignment.center, children: [
                  ToneChip(
                    tone: switch (r['status']) {
                      'evidenced' || 'evidenced_needs_confirmation' => Tone.success,
                      'adjacent' => Tone.accent,
                      'needs_your_input' => Tone.warning,
                      _ => Tone.neutral,
                    },
                    label: humanize('${r['status']}'),
                  ),
                  Text('${r['requirement']} (${r['type']})'),
                  if (r['note'] != null) Text('${r['note']}', style: Theme.of(context).textTheme.bodySmall),
                ]),
              ),
          ]),
        ),
        const SizedBox(height: AppSpacing.s3),
        SectionCard(
          title: 'Still needed',
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            if (pkg.unresolvedQuestions.isEmpty) const Text('Nothing outstanding.'),
            for (final q in pkg.unresolvedQuestions.cast<String>()) Text('• $q'),
            if (pkg.unresolvedQuestions.isNotEmpty)
              TextButton(onPressed: () => context.push('/applicant'), child: const Text('Add missing details')),
          ]),
        ),
        const SizedBox(height: AppSpacing.s3),
        SectionCard(
          title: 'Claim checks',
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            if (pkg.claimValidation.isEmpty) const Text('Every claim traces to your CV, profile or verified facts.'),
            for (final c in pkg.claimValidation.cast<Map>())
              Padding(
                padding: const EdgeInsets.only(bottom: 6),
                child: Wrap(spacing: 6, crossAxisAlignment: WrapCrossAlignment.center, children: [
                  ToneChip(tone: c['severity'] == 'high' ? Tone.danger : Tone.warning, icon: Icons.warning_amber, label: '${c['issue']}'),
                  Text('“${c['text']}”', style: Theme.of(context).textTheme.bodySmall),
                ]),
              ),
          ]),
        ),
        const SizedBox(height: AppSpacing.s3),
        SectionCard(
          title: 'Checklist',
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            for (final c in pkg.checklist.cast<Map>())
              Padding(
                padding: const EdgeInsets.only(bottom: 4),
                child: Row(children: [
                  ToneChip(tone: c['done'] == true ? Tone.success : Tone.neutral,
                      icon: c['done'] == true ? Icons.check : Icons.circle_outlined, label: c['done'] == true ? 'Done' : 'To do'),
                  const SizedBox(width: 8),
                  Expanded(child: Text('${c['item']}')),
                ]),
              ),
          ]),
        ),
        const SizedBox(height: AppSpacing.s3),
        SectionCard(
          title: 'History',
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            for (final e in app.events ?? const <ApplicationEventOut>[])
              Text('${fmtDate(e.createdAt)} · ${humanize(e.eventType)} (${e.actorType})', style: Theme.of(context).textTheme.bodySmall),
          ]),
        ),
        const SizedBox(height: AppSpacing.s4),
        Text("You'll see the complete final package before anything is sent.", style: Theme.of(context).textTheme.bodySmall),
        FilledButton(
          onPressed: _busy || dirty || !['ready_for_review', 'confirmed_for_submission'].contains(app.state) ? null : _requestConfirmation,
          child: const Text('Review final package'),
        ),
        if (dirty) Text('Save your edits first.', style: Theme.of(context).textTheme.bodySmall),
      ],
      TextButton(
        onPressed: _busy
            ? null
            : () async {
                if (!await confirmSheet(context, title: 'Cancel this application?',
                    body: "Pending confirmations are invalidated and the application is archived. Anything already submitted "
                        "can't be withdrawn from here.",
                    confirmLabel: 'Cancel application', destructive: true)) {
                  return;
                }
                String? message;
                await _act(() async {
                  final r = await api.post<Map<String, dynamic>>('/applications/${widget.id}/cancel');
                  message = r['message'] as String? ?? 'Cancelled.';
                }, null);
                if (context.mounted && message != null) showMessage(context, message!);
              },
        child: const Text('Cancel application'),
      ),
    ]);
  }

  /// MOB-003: every detail is shown before the Confirm control becomes available.
  Widget _confirmView(BuildContext context, Map<String, dynamic> s) {
    final warnings = (s['warnings'] as List).cast<Map>();
    final elig = Map<String, dynamic>.from(s['location_eligibility'] as Map);
    final expires = DateTime.tryParse(s['expires_at'] as String);
    final email = s['submission_mode'] == 'email' && s['email'] is Map ? Map<String, dynamic>.from(s['email'] as Map) : null;
    return ListView(key: const ValueKey('confirm-view'), padding: const EdgeInsets.all(AppSpacing.s4), children: [
      NoticeBox(text: '${s['notice']}', tone: Tone.warning),
      const SizedBox(height: AppSpacing.s4),
      _kv('Job', '${s['job_ref']} · ${s['role']}'),
      _kv('Employer', '${s['employer']}'),
      _kv('Destination domain', '${s['destination_domain']}'),
      _kv('Location eligibility', '“${elig['employer_wording'] ?? 'not stated'}” (${elig['status']})'),
      _kv('Package', 'revision ${s['package_revision']} · ${(s['package_hash'] as String).substring(0, 16)}…'),
      _kv('Submission', email != null
          ? 'Emailed from your mailbox (${email['from_address']})'
          : s['submission_mode'] == 'manual_handoff' ? 'You submit on the official page' : 'Authorized connector'),
      if (expires != null) _kv('Confirmation expires', expires.toLocal().toString().substring(0, 16)),
      const SizedBox(height: AppSpacing.s3),
      if (email != null) ...[
        SectionCard(
          title: 'Email',
          icon: Icons.outgoing_mail,
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            _kv('From', '${email['from_name']} <${email['from_address']}>'),
            _kv('To', '${email['to_address']}'),
            _kv('Reply-To', '${email['from_address']}'),
            _kv('Subject', '${email['subject']}'),
            _kv('Attached', '${email['attachment_name']} (your CV below, as a PDF)'),
            SelectableText('${email['body']}', key: const Key('confirm-email-body')),
          ]),
        ),
        const SizedBox(height: AppSpacing.s3),
      ] else if (s['email_unavailable_reason'] != null) ...[
        Text('Not sent by email: ${s['email_unavailable_reason']}', style: Theme.of(context).textTheme.bodySmall),
        const SizedBox(height: AppSpacing.s3),
      ],
      SectionCard(title: 'CV', child: SelectableText('${s['resume_text']}')),
      const SizedBox(height: AppSpacing.s3),
      SectionCard(title: 'Cover letter', child: SelectableText('${s['cover_letter_text']}')),
      const SizedBox(height: AppSpacing.s3),
      SectionCard(
        title: 'Answers and declarations',
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          for (final a in (s['answers'] as List).cast<Map>())
            Padding(
              padding: const EdgeInsets.only(bottom: 8),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Row(children: [
                  Expanded(child: Text('${a['question']}', style: const TextStyle(fontWeight: FontWeight.w600))),
                  if (a['sensitive'] == true) const ToneChip(tone: Tone.warning, label: 'declaration'),
                ]),
                Text('${(a['answer'] as String?)?.isNotEmpty == true ? a['answer'] : '(blank)'}'),
              ]),
            ),
        ]),
      ),
      const SizedBox(height: AppSpacing.s3),
      SectionCard(
        title: email != null ? 'Uploaded files (not attached to the email)' : 'Attachments',
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          if ((s['attachments'] as List).isEmpty) const Text('None'),
          for (final a in (s['attachments'] as List).cast<Map>()) Text('${a['filename']}'),
        ]),
      ),
      if (warnings.isNotEmpty) ...[
        const SizedBox(height: AppSpacing.s3),
        for (final w in warnings) Padding(padding: const EdgeInsets.only(bottom: 6), child: NoticeBox(text: '${w['detail']}', tone: Tone.warning)),
        CheckboxListTile(
          contentPadding: EdgeInsets.zero,
          value: _ack,
          onChanged: (v) => setState(() => _ack = v ?? false),
          title: const Text("I've checked these warnings and want to continue"),
        ),
      ],
      CheckboxListTile(
        key: const Key('reviewed-checkbox'),
        contentPadding: EdgeInsets.zero,
        value: _reviewed,
        onChanged: (v) => setState(() => _reviewed = v ?? false),
        title: const Text('I reviewed every document, answer and attachment above, and they are accurate'),
      ),
      const SizedBox(height: AppSpacing.s3),
      FilledButton(
        key: const Key('confirm-submit'),
        onPressed: _busy || !_reviewed || !_ack || (expires != null && expires.isBefore(DateTime.now())) ? null : _confirm,
        child: Text(email != null ? 'Confirm and send email' : 'Confirm submission'),
      ),
      TextButton(onPressed: () => setState(() => _summary = null), child: const Text('Back')),
    ]);
  }

  Widget _kv(String k, String v) => Padding(
        padding: const EdgeInsets.only(bottom: 6),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(k, style: Theme.of(context).textTheme.bodySmall),
          Text(v, style: const TextStyle(fontWeight: FontWeight.w600)),
        ]),
      );
}
