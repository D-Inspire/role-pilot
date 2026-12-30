import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/network/api_models.g.dart';
import '../../../core/providers.dart';
import '../../../core/status.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/widgets.dart';

final emailPreviewProvider = FutureProvider.autoDispose.family<EmailPreviewOut, String>((ref, appId) async =>
    EmailPreviewOut.fromJson(await ref.read(apiClientProvider).get<Map<String, dynamic>>('/applications/$appId/email-preview')));

/// The application email (web parity: EmailCard, PRD v1.2 Phase 4): what will be sent from the user's own mailbox,
/// an editable subject, and the outcome after sending. Sending only happens from the final confirmation.
class EmailCard extends ConsumerStatefulWidget {
  const EmailCard({super.key, required this.appId, required this.state, required this.mode, this.requiredAction, this.onChanged});
  final String appId;
  final String state;
  final String mode;
  final String? requiredAction;
  final VoidCallback? onChanged;
  @override
  ConsumerState<EmailCard> createState() => _EmailCardState();
}

class _EmailCardState extends ConsumerState<EmailCard> {
  final _subject = TextEditingController();
  String? _loaded;
  String? _busy;
  String? _error;

  @override
  void dispose() {
    _subject.dispose();
    super.dispose();
  }

  Future<void> _run(String label, Future<void> Function() fn) async {
    setState(() { _busy = label; _error = null; });
    try {
      await fn();
      ref.invalidate(emailPreviewProvider(widget.appId));
      widget.onChanged?.call();
    } catch (e) {
      setState(() => _error = errorText(e));
    } finally {
      if (mounted) setState(() => _busy = null);
    }
  }

  @override
  Widget build(BuildContext context) {
    final api = ref.read(apiClientProvider);
    final small = Theme.of(context).textTheme.bodySmall;
    if (widget.mode == 'email' && widget.state == 'outcome_unknown') {
      return SectionCard(
        title: 'Did the email go out?',
        icon: Icons.help_outline_rounded,
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          NoticeBox(text: widget.requiredAction ?? "Check your mailbox's Sent folder for this application email.", tone: Tone.warning),
          const SizedBox(height: AppSpacing.s2),
          Text("RolePilot never resends on its own, so you can't end up emailing the employer twice.", style: small),
          const SizedBox(height: AppSpacing.s2),
          FilledButton(
            key: const Key('email-was-sent'),
            onPressed: _busy != null ? null : () => _run('yes', () async {
              await api.post<Map<String, dynamic>>('/applications/${widget.appId}/email-outcome', data: {'sent': true});
            }),
            child: const Text("It's in my Sent folder"),
          ),
          OutlinedButton(
            key: const Key('email-not-sent'),
            onPressed: _busy != null ? null : () => _run('no', () async {
              await api.post<Map<String, dynamic>>('/applications/${widget.appId}/email-outcome', data: {'sent': false});
            }),
            child: const Text("It isn't there"),
          ),
          if (_error != null) ...[const SizedBox(height: AppSpacing.s2), NoticeBox(text: _error!, tone: Tone.danger)],
        ]),
      );
    }
    if (widget.mode == 'email' && const ['submitted', 'confirmed_for_submission', 'submitting'].contains(widget.state)) {
      return SectionCard(
        title: 'Application email',
        icon: Icons.mark_email_read_outlined,
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(widget.state == 'submitted' ? 'Sent from your mailbox. Replies will arrive in your inbox.' : 'Sending from your mailbox…'),
          TextButton(onPressed: () => context.push('/applications-sent?application=${widget.appId}'),
              child: const Text('View the sent message')),
        ]),
      );
    }
    return ref.watch(emailPreviewProvider(widget.appId)).maybeWhen(
          orElse: () => const SizedBox.shrink(),
          data: (p) {
            final e = p.email;
            if (!p.available || e == null) {
              return SectionCard(
                title: 'Send by email',
                icon: Icons.outgoing_mail,
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(p.reason ?? ''),
                  Text("Until then, you'll submit on the official application page.", style: small),
                  TextButton(onPressed: () => context.push('/mailboxes'), child: const Text('Mailboxes')),
                ]),
              );
            }
            if (_loaded != e.subject) {
              _loaded = e.subject;
              _subject.text = e.subject;
            }
            return SectionCard(
              title: 'Email to send',
              icon: Icons.outgoing_mail,
              child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                Text('From ${e.fromAddress}'),
                Text('To ${e.toAddress}', style: const TextStyle(fontWeight: FontWeight.w600)),
                Text('Attached ${e.attachmentName}', style: small),
                const SizedBox(height: AppSpacing.s2),
                TextField(key: const Key('email-subject'), controller: _subject, maxLength: 200,
                    decoration: const InputDecoration(labelText: 'Subject'), onChanged: (_) => setState(() {})),
                Wrap(spacing: AppSpacing.s2, children: [
                  FilledButton(
                    key: const Key('email-subject-save'),
                    onPressed: _busy != null || _subject.text.trim().isEmpty || _subject.text.trim() == e.subject
                        ? null
                        : () => _run('subject', () async {
                              await api.patch<Map<String, dynamic>>('/applications/${widget.appId}/email',
                                  data: {'email_subject': _subject.text.trim()});
                            }),
                    child: const Text('Save subject'),
                  ),
                  if (!e.subjectIsDefault)
                    TextButton(
                      onPressed: _busy != null ? null : () => _run('reset', () async {
                        await api.patch<Map<String, dynamic>>('/applications/${widget.appId}/email', data: {'email_subject': null});
                      }),
                      child: const Text('Use default'),
                    ),
                ]),
                ExpansionTile(
                  tilePadding: EdgeInsets.zero,
                  title: const Text('Email text (your cover letter)'),
                  children: [SelectableText(e.body, style: small)],
                ),
                if (_error != null) NoticeBox(text: _error!, tone: Tone.danger),
                Text('Nothing is sent until you choose “Review final package” and confirm.', style: small),
              ]),
            );
          },
        );
  }
}
