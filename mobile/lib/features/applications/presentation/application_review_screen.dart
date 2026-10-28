import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_models.g.dart';
import '../../../core/providers.dart';
import '../../../core/security/secure_screen.dart';
import '../../../core/status.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/widgets.dart';
import '../../jobs/presentation/job_detail_screen.dart';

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
    if (!await ref.read(biometricGateProvider).confirm('Confirm application submission')) return;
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
        appBar: AppBar(title: Text(_summary == null ? 'Application' : 'Final review')),
        body: AsyncBody(
          value: ref.watch(applicationProvider(widget.id)),
          onRetry: () => ref.invalidate(applicationProvider(widget.id)),
          builder: (app) => _summary != null ? _confirmView(context, _summary!) : _packageView(context, app),
        ),
      ),
    );
  }

  Widget _packageView(BuildContext context, ApplicationDetailOut app) {
    final pkg = app.package;
    final l = app.listing;
    // Distinct keys reset scroll so errors returned by the server are visible at the top.
    return ListView(key: const ValueKey('package-view'), padding: const EdgeInsets.all(AppSpacing.s4), children: [
      if (l != null) Text('J-${l.refNumber} · ${l.title}', style: Theme.of(context).textTheme.titleLarge),
      Text('${l?.employerName ?? ''} · ${app.destinationDomain ?? ''}'),
      const SizedBox(height: 8),
      StatusChip(app.state),
      if (_error != null) ...[const SizedBox(height: 12), NoticeBox(text: _error!, tone: Tone.danger)],
      if (app.state == 'needs_user_action') ...[
        const SizedBox(height: 12),
        NoticeBox(text: app.requiredUserAction ?? 'Your action is needed.', tone: Tone.warning),
        if (app.submissionMode == 'manual_handoff' && app.destinationUrl != null) ...[
          const SizedBox(height: 8),
          OutlinedButton(onPressed: () => openOfficialPage(context, app.destinationUrl!), child: const Text('Open official application page')),
          FilledButton(
            onPressed: () async {
              try {
                await ref.read(apiClientProvider).post<Map<String, dynamic>>('/applications/${widget.id}/mark-submitted', data: {});
                ref.invalidate(applicationProvider(widget.id));
              } catch (e) {
                if (context.mounted) showMessage(context, errorText(e));
              }
            },
            child: const Text('I submitted it'),
          ),
        ],
      ],
      if (pkg != null) ...[
        const SizedBox(height: AppSpacing.s4),
        SectionCard(title: 'CV variant (rev ${pkg.revision})', child: SelectableText(pkg.resumeText)),
        const SizedBox(height: AppSpacing.s3),
        SectionCard(title: 'Cover letter', child: SelectableText(pkg.coverLetterText)),
        const SizedBox(height: AppSpacing.s3),
        SectionCard(
          title: 'Answers',
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            for (final a in pkg.answersJson.cast<Map>())
              Padding(
                padding: const EdgeInsets.only(bottom: 8),
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text('${a['question']}', style: const TextStyle(fontWeight: FontWeight.w600)),
                  Text('${(a['answer'] as String?)?.isNotEmpty == true ? a['answer'] : '(blank — needs your answer)'}'),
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
            const SizedBox(height: 8),
            Text('Edit the package on the web app for long-form changes.', style: Theme.of(context).textTheme.bodySmall),
          ]),
        ),
        const SizedBox(height: AppSpacing.s4),
        FilledButton(
          onPressed: _busy || !['ready_for_review', 'confirmed_for_submission'].contains(app.state) ? null : _requestConfirmation,
          child: const Text('Review final package'),
        ),
      ],
    ]);
  }

  /// MOB-003: every detail is shown before the Confirm control becomes available.
  Widget _confirmView(BuildContext context, Map<String, dynamic> s) {
    final warnings = (s['warnings'] as List).cast<Map>();
    final elig = Map<String, dynamic>.from(s['location_eligibility'] as Map);
    final expires = DateTime.tryParse(s['expires_at'] as String);
    return ListView(key: const ValueKey('confirm-view'), padding: const EdgeInsets.all(AppSpacing.s4), children: [
      NoticeBox(text: '${s['notice']}', tone: Tone.warning),
      const SizedBox(height: AppSpacing.s4),
      _kv('Job', '${s['job_ref']} · ${s['role']}'),
      _kv('Employer', '${s['employer']}'),
      _kv('Destination domain', '${s['destination_domain']}'),
      _kv('Location eligibility', '“${elig['employer_wording'] ?? 'not stated'}” (${elig['status']})'),
      _kv('Package', 'revision ${s['package_revision']} · ${(s['package_hash'] as String).substring(0, 16)}…'),
      _kv('Submission', s['submission_mode'] == 'manual_handoff' ? 'You submit on the official page' : 'Authorized connector'),
      if (expires != null) _kv('Confirmation expires', expires.toLocal().toString().substring(0, 16)),
      const SizedBox(height: AppSpacing.s3),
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
        title: 'Attachments',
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
        child: const Text('Confirm submission'),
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
