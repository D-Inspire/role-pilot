import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_models.g.dart';
import '../../../core/providers.dart';
import '../../../core/status.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/app_bar.dart';
import '../../../core/ui/form_helpers.dart';
import '../../../core/ui/widgets.dart';

const _providerLabels = {'gmail': 'Gmail', 'microsoft': 'Outlook / Microsoft 365', 'smtp': 'SMTP'};
const _errors = {
  'authorization_cancelled': 'Connecting was cancelled.',
  'access_denied': "Permission wasn't granted, so nothing was connected.",
  'invalid_oauth_state': 'That sign-in link expired. Choose Connect again.',
};

final mailAccountsProvider = FutureProvider.autoDispose<MailAccountsOut>((ref) async =>
    MailAccountsOut.fromJson(await ref.read(apiClientProvider).get<Map<String, dynamic>>('/mail-accounts')));
final mailSetupProvider = FutureProvider.autoDispose<SetupGuideOut>((ref) async =>
    SetupGuideOut.fromJson(await ref.read(apiClientProvider).get<Map<String, dynamic>>('/mail-accounts/setup')));

/// Connected mailboxes (web parity: /settings/mailboxes, PRD v1.2 Phase 3). Each user connects their own mailbox —
/// app password or their own OAuth app. Nothing is sent from here. OAuth returns via rolepilot://app/mailboxes.
class MailboxesScreen extends ConsumerStatefulWidget {
  const MailboxesScreen({super.key, this.connected, this.email, this.error, this.message});
  final String? connected;
  final String? email;
  final String? error;
  final String? message;
  @override
  ConsumerState<MailboxesScreen> createState() => _MailboxesScreenState();
}

class _MailboxesScreenState extends ConsumerState<MailboxesScreen> {
  String _method = 'smtp';

  @override
  Widget build(BuildContext context) {
    final banner = widget.connected != null
        ? NoticeBox(text: 'Connected ${widget.email ?? widget.connected}. Nothing was sent.', tone: Tone.success)
        : widget.error != null
            ? NoticeBox(text: widget.message ?? _errors[widget.error] ?? "Couldn't connect (${widget.error}).", tone: Tone.danger)
            : null;
    return Scaffold(
      appBar: const RpAppBar(title: Text('Mailboxes')),
      body: RefreshIndicator(
        onRefresh: () async => ref.invalidate(mailAccountsProvider),
        child: AsyncBody(
          value: ref.watch(mailAccountsProvider),
          onRetry: () => ref.invalidate(mailAccountsProvider),
          builder: (data) => ListView(padding: const EdgeInsets.all(AppSpacing.s4), children: [
            Text('Connect your own email account so RolePilot can send applications from it — only after you confirm '
                'each one. Replies come straight to your inbox.', style: Theme.of(context).textTheme.bodySmall),
            const SizedBox(height: AppSpacing.s3),
            if (banner != null) ...[banner, const SizedBox(height: AppSpacing.s3)],
            SectionCard(
              title: 'Your mailboxes',
              icon: Icons.mail_outline_rounded,
              child: data.accounts.isEmpty
                  ? const Text('No mailbox connected yet. Add one below.')
                  : Column(children: [
                      for (final a in data.accounts) _AccountTile(account: a, applicantEmail: data.applicantEmail),
                    ]),
            ),
            const SizedBox(height: AppSpacing.s3),
            SectionCard(
              title: 'Add a mailbox',
              child: ref.watch(mailSetupProvider).when(
                    loading: () => const LinearProgressIndicator(),
                    error: (e, _) => NoticeBox(text: errorText(e), tone: Tone.danger),
                    data: (guide) => Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                      SegmentedButton<String>(
                        segments: const [
                          ButtonSegment(value: 'smtp', label: Text('App password')),
                          ButtonSegment(value: 'gmail', label: Text('Gmail')),
                          ButtonSegment(value: 'microsoft', label: Text('Outlook')),
                        ],
                        selected: {_method},
                        onSelectionChanged: (s) => setState(() => _method = s.first),
                      ),
                      const SizedBox(height: AppSpacing.s3),
                      if (_method == 'smtp')
                        _SmtpForm(guide: guide.smtp)
                      else
                        _OAuthSetup(
                          key: ValueKey(_method),
                          provider: _method,
                          guide: _method == 'gmail' ? guide.gmail : guide.microsoft,
                          app: MailAppOut.fromJson(Map<String, dynamic>.from(data.apps[_method] as Map)),
                        ),
                    ]),
                  ),
            ),
            const SizedBox(height: AppSpacing.s3),
            Text('Your app passwords, client secrets and sign-in tokens are encrypted and only used for your account. '
                'RolePilot never shows them again and never reads your inbox.', style: Theme.of(context).textTheme.bodySmall),
          ]),
        ),
      ),
    );
  }
}

Widget _steps(BuildContext context, List<dynamic> steps) => Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      for (final (i, s) in steps.cast<Map>().indexed)
        Padding(
          padding: const EdgeInsets.only(bottom: AppSpacing.s1),
          child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text('${i + 1}. '),
            Expanded(child: Text('${s['text']}')),
            if (s['url'] != null)
              TextButton(onPressed: () => openLink(context, '${s['url']}'), child: const Text('Open')),
          ]),
        ),
    ]);

class _AccountTile extends ConsumerStatefulWidget {
  const _AccountTile({required this.account, required this.applicantEmail});
  final MailAccountOut account;
  final String? applicantEmail;
  @override
  ConsumerState<_AccountTile> createState() => _AccountTileState();
}

class _AccountTileState extends ConsumerState<_AccountTile> {
  bool _keepBoth = false;

  Future<void> _act(Future<void> Function() fn, String ok) async {
    if (await runAction(context, fn, ok: ok)) ref.invalidate(mailAccountsProvider);
  }

  @override
  Widget build(BuildContext context) {
    final a = widget.account;
    final api = ref.read(apiClientProvider);
    final mismatch = widget.applicantEmail != null &&
        widget.applicantEmail!.toLowerCase() != a.emailAddress.toLowerCase() && !_keepBoth;
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: AppSpacing.s2),
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Text(a.emailAddress, style: const TextStyle(fontWeight: FontWeight.w600)),
        Text('${_providerLabels[a.provider] ?? a.provider}${a.smtpHost != null ? ' · ${a.smtpHost}:${a.smtpPort}' : ''}',
            style: Theme.of(context).textTheme.bodySmall),
        const SizedBox(height: AppSpacing.s1),
        Wrap(spacing: AppSpacing.s2, children: [
          if (a.isDefault) const ToneChip(tone: Tone.info, label: 'Default'),
          ToneChip(
            tone: a.status == 'connected' ? Tone.success : (a.status == 'expired' ? Tone.warning : Tone.danger),
            label: a.status == 'connected' ? 'Connected' : (a.status == 'expired' ? 'Needs reconnecting' : a.status),
          ),
        ]),
        if (a.lastError != null) ...[const SizedBox(height: AppSpacing.s2), NoticeBox(text: a.lastError!, tone: Tone.warning)],
        if (mismatch) ...[
          const SizedBox(height: AppSpacing.s2),
          NoticeBox(text: 'Your CV shows ${widget.applicantEmail}; applications would be sent from ${a.emailAddress}.'),
          Wrap(spacing: AppSpacing.s2, children: [
            TextButton(
              key: Key('use-on-cv-${a.id}'),
              onPressed: () => _act(() async {
                await api.put<Map<String, dynamic>>('/profile/applicant', data: {'values': {'email': a.emailAddress}});
              }, 'Your CV now shows ${a.emailAddress}.'),
              child: Text('Use ${a.emailAddress} on my CV'),
            ),
            TextButton(onPressed: () => setState(() => _keepBoth = true), child: const Text('Keep both')),
          ]),
        ],
        Wrap(spacing: AppSpacing.s2, children: [
          OutlinedButton(
            key: Key('test-${a.id}'),
            onPressed: () => _act(() async { await api.post<Map<String, dynamic>>('/mail-accounts/${a.id}/test'); },
                'Checked — nothing was sent.'),
            child: const Text('Test'),
          ),
          if (!a.isDefault)
            TextButton(
              onPressed: () => _act(() async { await api.post<Map<String, dynamic>>('/mail-accounts/${a.id}/default'); },
                  'Default mailbox changed.'),
              child: const Text('Make default'),
            ),
          TextButton(
            onPressed: () async {
              if (!await confirmSheet(context, title: 'Disconnect ${a.emailAddress}?',
                  body: "RolePilot deletes the stored sign-in. Applications can't be emailed from it until you connect again.",
                  confirmLabel: 'Disconnect', destructive: true)) {
                return;
              }
              await _act(() async { await api.delete<Map<String, dynamic>>('/mail-accounts/${a.id}', query: {'confirm': 'true'}); },
                  'Disconnected.');
            },
            child: const Text('Disconnect'),
          ),
        ]),
        const Divider(),
      ]),
    );
  }
}

class _SmtpForm extends ConsumerStatefulWidget {
  const _SmtpForm({required this.guide});
  final Map<String, dynamic> guide;
  @override
  ConsumerState<_SmtpForm> createState() => _SmtpFormState();
}

class _SmtpFormState extends ConsumerState<_SmtpForm> {
  late final List<Map<String, dynamic>> _presets =
      (widget.guide['presets'] as List).map((e) => Map<String, dynamic>.from(e as Map)).toList();
  late String _preset = '${_presets.first['key']}';
  final _email = TextEditingController();
  final _name = TextEditingController();
  final _password = TextEditingController();
  final _username = TextEditingController();
  late final _host = TextEditingController(text: '${_presets.first['host']}');
  late int _port = _presets.first['port'] as int;
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    for (final c in [_email, _name, _password, _username, _host]) {
      c.dispose();
    }
    super.dispose();
  }

  Map<String, dynamic> get _current => _presets.firstWhere((p) => p['key'] == _preset);

  Future<void> _save() async {
    setState(() { _busy = true; _error = null; });
    try {
      await ref.read(apiClientProvider).post<Map<String, dynamic>>('/mail-accounts/smtp', data: {
        'email_address': _email.text.trim(),
        'display_name': _name.text.trim().isEmpty ? null : _name.text.trim(),
        'host': _host.text.trim(),
        'port': _port,
        'security': _port == 465 ? 'ssl' : 'starttls',
        'username': _username.text.trim().isEmpty ? null : _username.text.trim(),
        'password': _password.text.trim(),
      });
      _password.clear();
      ref.invalidate(mailAccountsProvider);
      if (mounted) showMessage(context, 'Connected. RolePilot signed in to check it — nothing was sent.');
    } catch (e) {
      setState(() => _error = errorText(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final p = _current;
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Text('${widget.guide['summary']}', style: Theme.of(context).textTheme.bodySmall),
      const SizedBox(height: AppSpacing.s2),
      _steps(context, widget.guide['steps'] as List),
      LabeledDropdown(
        label: 'Email provider',
        value: _preset,
        options: {for (final x in _presets) '${x['key']}': '${x['label']}'},
        onChanged: (v) => setState(() {
          _preset = v;
          _host.text = '${_current['host']}';
          _port = _current['port'] as int;
        }),
      ),
      Wrap(spacing: AppSpacing.s2, children: [
        if (p['two_step_url'] != null)
          TextButton(onPressed: () => openLink(context, '${p['two_step_url']}'), child: const Text('Turn on 2-step verification')),
        if (p['app_password_url'] != null)
          TextButton(onPressed: () => openLink(context, '${p['app_password_url']}'), child: const Text('Create an app password')),
      ]),
      if ('${p['note']}'.isNotEmpty) Text('${p['note']}', style: Theme.of(context).textTheme.bodySmall),
      TextField(key: const Key('smtp-email'), controller: _email, keyboardType: TextInputType.emailAddress, autocorrect: false,
          decoration: const InputDecoration(labelText: 'Email address'), onChanged: (_) => setState(() {})),
      TextField(controller: _name, decoration: const InputDecoration(labelText: 'Your name (shown to employers)')),
      TextField(key: const Key('smtp-password'), controller: _password, obscureText: true, autocorrect: false,
          decoration: const InputDecoration(labelText: 'App password',
              helperText: 'Not your normal password — an app password you created for RolePilot.'),
          onChanged: (_) => setState(() {})),
      TextField(controller: _username, autocorrect: false,
          decoration: const InputDecoration(labelText: 'Username (if different from the email)')),
      TextField(key: const Key('smtp-host'), controller: _host, autocorrect: false,
          decoration: const InputDecoration(labelText: 'SMTP server')),
      LabeledDropdown(
        label: 'Port',
        value: '$_port',
        options: const {'587': '587 (STARTTLS)', '465': '465 (SSL)', '2525': '2525 (STARTTLS)'},
        onChanged: (v) => setState(() => _port = int.parse(v)),
      ),
      if (_error != null) ...[const SizedBox(height: AppSpacing.s2), NoticeBox(text: _error!, tone: Tone.danger)],
      const SizedBox(height: AppSpacing.s3),
      FilledButton(
        key: const Key('smtp-save'),
        onPressed: _busy || _email.text.trim().isEmpty || _password.text.trim().isEmpty ? null : _save,
        child: Text(_busy ? 'Checking…' : 'Test and save'),
      ),
    ]);
  }
}

class _OAuthSetup extends ConsumerStatefulWidget {
  const _OAuthSetup({super.key, required this.provider, required this.guide, required this.app});
  final String provider;
  final Map<String, dynamic> guide;
  final MailAppOut app;
  @override
  ConsumerState<_OAuthSetup> createState() => _OAuthSetupState();
}

class _OAuthSetupState extends ConsumerState<_OAuthSetup> {
  final _id = TextEditingController();
  final _secret = TextEditingController();
  final _tenant = TextEditingController();

  @override
  void dispose() {
    for (final c in [_id, _secret, _tenant]) {
      c.dispose();
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final api = ref.read(apiClientProvider);
    final g = widget.guide;
    final ms = widget.provider == 'microsoft';
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Text('${g['summary']}', style: Theme.of(context).textTheme.bodySmall),
      const SizedBox(height: AppSpacing.s2),
      _steps(context, g['steps'] as List),
      Text('Redirect URI to paste', style: Theme.of(context).textTheme.titleSmall),
      SelectableText('${g['redirect_uri']}', style: Theme.of(context).textTheme.bodySmall),
      Align(
        alignment: Alignment.centerLeft,
        child: TextButton.icon(
          icon: const Icon(Icons.copy_rounded, size: 18),
          label: const Text('Copy redirect URI'),
          onPressed: () async {
            await Clipboard.setData(ClipboardData(text: '${g['redirect_uri']}'));
            if (context.mounted) showMessage(context, 'Redirect URI copied.');
          },
        ),
      ),
      Text('Permissions to add: ${(g['scopes'] as List).join(', ')}. RolePilot only sends — it never reads your mail.',
          style: Theme.of(context).textTheme.bodySmall),
      const SizedBox(height: AppSpacing.s3),
      if (widget.app.configured) ...[
        Text('Your app is saved (Client ID ${widget.app.clientIdHint}${widget.app.tenant != null ? ', tenant ${widget.app.tenant}' : ''}).'),
        const SizedBox(height: AppSpacing.s2),
        FilledButton(
          key: Key('connect-${widget.provider}'),
          onPressed: () => runAction(context, () async {
            final r = await api.post<Map<String, dynamic>>('/mail-accounts/oauth/${widget.provider}/start', query: {'client': 'mobile'});
            if (context.mounted) await openLink(context, '${r['authorization_url']}');
          }),
          child: Text('Connect ${ms ? 'Outlook' : 'Gmail'}'),
        ),
        TextButton(
          onPressed: () async {
            if (await runAction(context, () async { await api.delete<Map<String, dynamic>>('/mail-accounts/apps/${widget.provider}'); },
                ok: 'App settings removed.')) {
              ref.invalidate(mailAccountsProvider);
            }
          },
          child: const Text('Remove app settings'),
        ),
      ] else ...[
        TextField(key: const Key('oauth-client-id'), controller: _id, autocorrect: false,
            decoration: InputDecoration(labelText: ms ? 'Application (client) ID' : 'Client ID'), onChanged: (_) => setState(() {})),
        TextField(key: const Key('oauth-client-secret'), controller: _secret, obscureText: true, autocorrect: false,
            decoration: InputDecoration(labelText: ms ? 'Client secret value' : 'Client secret'), onChanged: (_) => setState(() {})),
        if (ms)
          TextField(controller: _tenant, autocorrect: false,
              decoration: const InputDecoration(labelText: 'Tenant (optional)', helperText: 'Leave blank for “common”.')),
        const SizedBox(height: AppSpacing.s3),
        FilledButton(
          key: const Key('oauth-save'),
          onPressed: _id.text.trim().isEmpty || _secret.text.trim().isEmpty
              ? null
              : () async {
                  final ok = await runAction(context, () async {
                    await api.put<Map<String, dynamic>>('/mail-accounts/apps/${widget.provider}', data: {
                      'client_id': _id.text.trim(),
                      'client_secret': _secret.text.trim(),
                      'tenant': _tenant.text.trim().isEmpty ? null : _tenant.text.trim(),
                    });
                  }, ok: 'Saved. Now choose Connect.');
                  if (ok) ref.invalidate(mailAccountsProvider);
                },
          child: const Text('Save app settings'),
        ),
      ],
    ]);
  }
}
