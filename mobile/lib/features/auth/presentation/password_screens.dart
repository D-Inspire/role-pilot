import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/network/api_models.g.dart';
import '../../../core/providers.dart';
import '../../../core/status.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/form_helpers.dart';
import '../../../core/ui/widgets.dart';

String? _newPasswordRule(String? v) => (v == null || v.length < 12) ? 'Use at least 12 characters' : null;

/// Step 1 of the reset flow: the server emails a link (web page or `rolepilot://app/reset-password?token=…`).
class ForgotPasswordScreen extends ConsumerStatefulWidget {
  const ForgotPasswordScreen({super.key});
  @override
  ConsumerState<ForgotPasswordScreen> createState() => _ForgotPasswordScreenState();
}

class _ForgotPasswordScreenState extends ConsumerState<ForgotPasswordScreen> {
  final _form = GlobalKey<FormState>();
  final _email = TextEditingController();
  ForgotPasswordOut? _result;
  String? _error;
  bool _busy = false;

  Future<void> _submit() async {
    if (!_form.currentState!.validate()) return;
    setState(() { _busy = true; _error = null; });
    try {
      final r = await ref.read(apiClientProvider)
          .post<Map<String, dynamic>>('/auth/password/forgot', data: {'email': _email.text.trim()});
      setState(() => _result = ForgotPasswordOut.fromJson(r));
    } catch (e) {
      setState(() => _error = errorText(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final result = _result;
    return Scaffold(
      appBar: AppBar(title: const Text('Reset password')),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(AppSpacing.s5),
          child: result != null
              ? Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                  NoticeBox(text: result.message, tone: Tone.success),
                  const SizedBox(height: AppSpacing.s3),
                  const Text('Open the link in the email to choose a new password, then come back and sign in.'),
                  if (result.devResetToken != null) ...[
                    const SizedBox(height: AppSpacing.s4),
                    const NoticeBox(text: "Development mode: email isn't configured on this server.", tone: Tone.warning),
                    const SizedBox(height: AppSpacing.s3),
                    FilledButton(
                      onPressed: () => context.pushReplacement(
                          Uri(path: '/reset-password', queryParameters: {'token': result.devResetToken}).toString()),
                      child: const Text('Choose a new password'),
                    ),
                  ],
                  const SizedBox(height: AppSpacing.s3),
                  TextButton(onPressed: () => context.pop(), child: const Text('Back to sign in')),
                ])
              : Form(
                  key: _form,
                  child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                    const Text("Enter your account email and we'll send you a link to choose a new password."),
                    const SizedBox(height: AppSpacing.s5),
                    if (_error != null) ...[NoticeBox(text: _error!, tone: Tone.danger), const SizedBox(height: AppSpacing.s4)],
                    TextFormField(
                      key: const Key('forgot-email'),
                      controller: _email,
                      keyboardType: TextInputType.emailAddress,
                      autofillHints: const [AutofillHints.email],
                      decoration: const InputDecoration(labelText: 'Email'),
                      validator: (v) => (v == null || !v.contains('@')) ? 'Enter a valid email' : null,
                    ),
                    const SizedBox(height: AppSpacing.s5),
                    FilledButton(onPressed: _busy ? null : _submit, child: Text(_busy ? 'Sending…' : 'Send reset link')),
                  ]),
                ),
        ),
      ),
    );
  }
}

/// Step 2: set the new password with the token from the emailed link (or pasted from it).
class ResetPasswordScreen extends ConsumerStatefulWidget {
  const ResetPasswordScreen({super.key, this.token});
  final String? token;
  @override
  ConsumerState<ResetPasswordScreen> createState() => _ResetPasswordScreenState();
}

class _ResetPasswordScreenState extends ConsumerState<ResetPasswordScreen> {
  final _form = GlobalKey<FormState>();
  late final _token = TextEditingController(text: widget.token ?? '');
  final _password = TextEditingController();
  final _confirm = TextEditingController();
  String? _error;
  String? _done;
  bool _busy = false;

  Future<void> _submit() async {
    if (!_form.currentState!.validate()) return;
    setState(() { _busy = true; _error = null; });
    try {
      final r = await ref.read(apiClientProvider).post<Map<String, dynamic>>('/auth/password/reset',
          data: {'token': _token.text.trim(), 'new_password': _password.text});
      setState(() => _done = r['message'] as String);
    } catch (e) {
      setState(() => _error = errorText(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Choose a new password')),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(AppSpacing.s5),
          child: _done != null
              ? Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                  NoticeBox(text: _done!, tone: Tone.success),
                  const SizedBox(height: AppSpacing.s4),
                  FilledButton(onPressed: () => context.go('/login'), child: const Text('Sign in')),
                ])
              : Form(
                  key: _form,
                  child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                    const Text("You'll be signed out everywhere and can sign in with the new password."),
                    const SizedBox(height: AppSpacing.s5),
                    if (_error != null) ...[NoticeBox(text: _error!, tone: Tone.danger), const SizedBox(height: AppSpacing.s4)],
                    if (widget.token == null) ...[
                      TextFormField(
                        key: const Key('reset-token'),
                        controller: _token,
                        decoration: const InputDecoration(labelText: 'Reset code', helperText: 'Paste the code from the reset link'),
                        validator: (v) => (v == null || v.trim().isEmpty) ? 'Paste the code from your email' : null,
                      ),
                      const SizedBox(height: AppSpacing.s4),
                    ],
                    PasswordField(
                      key: const Key('reset-password'),
                      controller: _password,
                      label: 'New password',
                      helperText: 'At least 12 characters',
                      validator: _newPasswordRule,
                      autofillHints: const [AutofillHints.newPassword],
                    ),
                    const SizedBox(height: AppSpacing.s4),
                    PasswordField(
                      key: const Key('reset-confirm'),
                      controller: _confirm,
                      label: 'Repeat new password',
                      validator: (v) => v != _password.text ? "Passwords don't match" : null,
                    ),
                    const SizedBox(height: AppSpacing.s5),
                    FilledButton(onPressed: _busy ? null : _submit, child: Text(_busy ? 'Saving…' : 'Set new password')),
                  ]),
                ),
        ),
      ),
    );
  }
}

/// Settings → Change password (signed in). Other devices are signed out by the server.
class ChangePasswordScreen extends ConsumerStatefulWidget {
  const ChangePasswordScreen({super.key});
  @override
  ConsumerState<ChangePasswordScreen> createState() => _ChangePasswordScreenState();
}

class _ChangePasswordScreenState extends ConsumerState<ChangePasswordScreen> {
  final _form = GlobalKey<FormState>();
  final _current = TextEditingController();
  final _password = TextEditingController();
  final _confirm = TextEditingController();
  String? _error;
  bool _busy = false;

  Future<void> _submit() async {
    if (!_form.currentState!.validate()) return;
    setState(() { _busy = true; _error = null; });
    try {
      final r = await ref.read(apiClientProvider).post<Map<String, dynamic>>('/auth/password/change',
          data: {'current_password': _current.text, 'new_password': _password.text});
      if (!mounted) return;
      showMessage(context, r['message'] as String);
      context.pop();
    } catch (e) {
      setState(() => _error = errorText(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Change password')),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(AppSpacing.s5),
          child: Form(
            key: _form,
            child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              if (_error != null) ...[NoticeBox(text: _error!, tone: Tone.danger), const SizedBox(height: AppSpacing.s4)],
              PasswordField(
                key: const Key('change-current'),
                controller: _current,
                label: 'Current password',
                validator: (v) => (v == null || v.isEmpty) ? 'Enter your current password' : null,
              ),
              const SizedBox(height: AppSpacing.s4),
              PasswordField(
                key: const Key('change-new'),
                controller: _password,
                label: 'New password',
                helperText: 'At least 12 characters',
                validator: _newPasswordRule,
                autofillHints: const [AutofillHints.newPassword],
              ),
              const SizedBox(height: AppSpacing.s4),
              PasswordField(
                key: const Key('change-confirm'),
                controller: _confirm,
                label: 'Repeat new password',
                validator: (v) => v != _password.text ? "Passwords don't match" : null,
              ),
              const SizedBox(height: AppSpacing.s3),
              Text("You'll stay signed in here; other devices will be signed out.", style: Theme.of(context).textTheme.bodySmall),
              const SizedBox(height: AppSpacing.s5),
              FilledButton(onPressed: _busy ? null : _submit, child: Text(_busy ? 'Saving…' : 'Change password')),
            ]),
          ),
        ),
      ),
    );
  }
}
