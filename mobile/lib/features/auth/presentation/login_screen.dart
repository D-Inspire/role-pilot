import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/network/api_client.dart';
import '../../../core/providers.dart';
import '../../../core/status.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/form_helpers.dart';
import '../../../core/ui/widgets.dart';
import 'auth_scaffold.dart';

class LoginScreen extends ConsumerStatefulWidget {
  const LoginScreen({super.key});
  @override
  ConsumerState<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends ConsumerState<LoginScreen> {
  final _form = GlobalKey<FormState>();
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
      await ref.read(authProvider.notifier).signIn(_email.text.trim(), _password.text);
    } on ApiException catch (e) {
      if (e.code == 'email_not_verified') {
        // The server has just emailed a fresh code — continue on the verification page.
        final email = e.details['email'] as String? ?? _email.text.trim();
        final dev = e.details['dev_verification_code'] as String?;
        if (mounted) context.push(Uri(path: '/verify-email', queryParameters: {'email': email, 'dev': ?dev}).toString());
      } else {
        setState(() => _error = errorText(e));
      }
    } catch (e) {
      setState(() => _error = errorText(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return AuthScaffold(
      title: 'Welcome back',
      subtitle: 'Sign in to continue to RolePilot.',
      child: AutofillGroup(
        child: Form(
          key: _form,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              if (_error != null) ...[NoticeBox(text: _error!, tone: Tone.danger), const SizedBox(height: AppSpacing.s4)],
              TextFormField(
                key: const Key('email'),
                controller: _email,
                keyboardType: TextInputType.emailAddress,
                autofillHints: const [AutofillHints.email],
                decoration: const InputDecoration(labelText: 'Email', prefixIcon: Icon(Icons.mail_outline_rounded)),
                validator: (v) => (v == null || !v.contains('@')) ? 'Enter a valid email' : null,
              ),
              const SizedBox(height: AppSpacing.s4),
              PasswordField(
                key: const Key('password'),
                controller: _password,
                label: 'Password',
                validator: (v) => (v == null || v.isEmpty) ? 'Password is required' : null,
              ),
              Align(
                alignment: Alignment.centerRight,
                child: TextButton(onPressed: () => context.push('/forgot-password'), child: const Text('Forgot password?')),
              ),
              const SizedBox(height: AppSpacing.s2),
              FilledButton(onPressed: _busy ? null : _submit, child: Text(_busy ? 'Signing in…' : 'Sign in')),
              const SizedBox(height: AppSpacing.s3),
              OutlinedButton(onPressed: () => context.push('/register'), child: const Text('Create an account')),
            ],
          ),
        ),
      ),
    );
  }
}
