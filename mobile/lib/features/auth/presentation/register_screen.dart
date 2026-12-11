import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_timezone/flutter_timezone.dart';
import 'package:go_router/go_router.dart';

import '../../../core/providers.dart';
import '../../../core/status.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/form_helpers.dart';
import '../../../core/ui/widgets.dart';
import 'auth_scaffold.dart';

Future<String> deviceTimezone() async {
  try {
    // A plugin that never answers must not block sign-up; the timezone can be changed later in Settings.
    return (await FlutterTimezone.getLocalTimezone().timeout(const Duration(seconds: 3))).identifier;
  } catch (_) {
    return 'UTC';
  }
}

/// Account creation (web parity: /register). Continues to email verification, then onboarding.
class RegisterScreen extends ConsumerStatefulWidget {
  const RegisterScreen({super.key});
  @override
  ConsumerState<RegisterScreen> createState() => _RegisterScreenState();
}

class _RegisterScreenState extends ConsumerState<RegisterScreen> {
  final _form = GlobalKey<FormState>();
  final _name = TextEditingController();
  final _email = TextEditingController();
  final _password = TextEditingController();
  String? _error;
  bool _busy = false;

  Future<void> _submit() async {
    if (!_form.currentState!.validate()) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final email = _email.text.trim();
      final user = await ref
          .read(apiClientProvider)
          .post<Map<String, dynamic>>(
            '/auth/register',
            data: {
              'display_name': _name.text.trim(),
              'email': email,
              'password': _password.text,
              'timezone': await deviceTimezone(),
            },
          );
      if (user['email_verified'] == false) {
        // A 6-digit code is on its way; the account is usable once the email is confirmed.
        final dev = user['dev_verification_code'] as String?;
        if (mounted) {
          context.pushReplacement(
              Uri(path: '/verify-email', queryParameters: {'email': email, 'dev': ?dev}).toString());
        }
        return;
      }
      await ref.read(authProvider.notifier).signIn(email, _password.text);
      if (mounted) context.go('/onboarding');
    } catch (e) {
      setState(() => _error = errorText(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return AuthScaffold(
      title: 'Create your account',
      subtitle: 'It takes less than a minute.',
      child: Form(
        key: _form,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            const Text('Nothing is ever published or submitted without your say-so.'),
            const SizedBox(height: AppSpacing.s5),
            if (_error != null) ...[NoticeBox(text: _error!, tone: Tone.danger), const SizedBox(height: AppSpacing.s4)],
            TextFormField(
              key: const Key('register-name'),
              controller: _name,
              autofillHints: const [AutofillHints.name],
              decoration: const InputDecoration(labelText: 'Your name'),
              validator: (v) => (v == null || v.trim().isEmpty) ? 'Your name is required' : null,
            ),
            const SizedBox(height: AppSpacing.s4),
            TextFormField(
              key: const Key('register-email'),
              controller: _email,
              keyboardType: TextInputType.emailAddress,
              autofillHints: const [AutofillHints.email],
              decoration: const InputDecoration(labelText: 'Email'),
              validator: (v) => (v == null || !v.contains('@')) ? 'Enter a valid email' : null,
            ),
            const SizedBox(height: AppSpacing.s4),
            PasswordField(
              key: const Key('register-password'),
              controller: _password,
              label: 'Password',
              helperText: 'At least 12 characters',
              validator: (v) => (v == null || v.length < 12) ? 'Use at least 12 characters' : null,
              autofillHints: const [AutofillHints.newPassword],
            ),
            const SizedBox(height: AppSpacing.s5),
            FilledButton(onPressed: _busy ? null : _submit, child: Text(_busy ? 'Creating…' : 'Create account')),
            TextButton(onPressed: () => context.pop(), child: const Text('Already registered? Sign in')),
          ],
        ),
      ),
    );
  }
}
