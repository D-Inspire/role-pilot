import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/network/api_models.g.dart';
import '../../../core/providers.dart';
import '../../../core/status.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/widgets.dart';
import 'auth_scaffold.dart';

const _resendSeconds = 60;

/// Email confirmation (web parity: /verify-email). Reached after sign-up, or when signing in before verifying —
/// in both cases the server has just emailed a 6-digit code. A correct code signs the user in.
class VerifyEmailScreen extends ConsumerStatefulWidget {
  const VerifyEmailScreen({super.key, required this.email, this.devCode});
  final String email;
  final String? devCode;
  @override
  ConsumerState<VerifyEmailScreen> createState() => _VerifyEmailScreenState();
}

class _VerifyEmailScreenState extends ConsumerState<VerifyEmailScreen> {
  final _code = TextEditingController();
  String? _devCode;
  String? _error;
  String? _info;
  bool _busy = false;
  int _wait = _resendSeconds;
  Timer? _timer;

  @override
  void initState() {
    super.initState();
    _devCode = widget.devCode;
    _startCountdown(_resendSeconds);
  }

  @override
  void dispose() {
    _timer?.cancel();
    _code.dispose();
    super.dispose();
  }

  void _startCountdown(int seconds) {
    _timer?.cancel();
    setState(() => _wait = seconds);
    _timer = Timer.periodic(const Duration(seconds: 1), (t) {
      if (!mounted) return t.cancel();
      setState(() => _wait = _wait > 0 ? _wait - 1 : 0);
      if (_wait == 0) t.cancel();
    });
  }

  Future<void> _verify() async {
    final code = _code.text.trim();
    if (!RegExp(r'^\d{6}$').hasMatch(code)) {
      setState(() => _error = 'Enter the 6-digit code from the email');
      return;
    }
    setState(() { _busy = true; _error = null; });
    try {
      await ref.read(authProvider.notifier).verifyEmail(widget.email, code);
      if (mounted) context.go('/onboarding');
    } catch (e) {
      if (mounted) setState(() { _error = errorText(e); _busy = false; });
    }
  }

  Future<void> _resend() async {
    setState(() { _error = null; _info = null; });
    try {
      final r = ResendCodeOut.fromJson(await ref.read(apiClientProvider)
          .post<Map<String, dynamic>>('/auth/email/resend', data: {'email': widget.email}));
      setState(() {
        _info = r.message;
        _devCode = r.devVerificationCode ?? _devCode;
      });
      final retry = r.retryAfterSeconds ?? 0;
      _startCountdown(retry > 0 ? retry : _resendSeconds);
    } catch (e) {
      setState(() => _error = errorText(e));
    }
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return AuthScaffold(
      title: 'Verify your email',
      subtitle: 'One quick step to secure your account.',
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text.rich(TextSpan(children: [
            const TextSpan(text: 'We sent a 6-digit code to '),
            TextSpan(text: widget.email, style: const TextStyle(fontWeight: FontWeight.w600)),
            const TextSpan(text: '. It expires in 15 minutes.'),
          ])),
          const SizedBox(height: AppSpacing.s5),
          if (_error != null) ...[NoticeBox(text: _error!, tone: Tone.danger), const SizedBox(height: AppSpacing.s4)],
          if (_info != null) ...[NoticeBox(text: _info!, tone: Tone.success), const SizedBox(height: AppSpacing.s4)],
          if (_devCode != null) ...[
            NoticeBox(text: "Development mode: email isn't configured on this server. Your code is $_devCode",
                tone: Tone.warning),
            const SizedBox(height: AppSpacing.s4),
          ],
          TextField(
            key: const Key('verify-code'),
            controller: _code,
            autofocus: true,
            keyboardType: TextInputType.number,
            textAlign: TextAlign.center,
            maxLength: 6,
            autofillHints: const [AutofillHints.oneTimeCode],
            inputFormatters: [FilteringTextInputFormatter.digitsOnly],
            style: Theme.of(context).textTheme.headlineSmall?.copyWith(letterSpacing: 8, fontWeight: FontWeight.w600),
            decoration: const InputDecoration(labelText: 'Verification code', counterText: ''),
            onSubmitted: (_) => _busy ? null : _verify(),
          ),
          const SizedBox(height: AppSpacing.s5),
          FilledButton(onPressed: _busy ? null : _verify, child: Text(_busy ? 'Verifying…' : 'Verify email')),
          const SizedBox(height: AppSpacing.s3),
          Text("Didn't get it? Check your spam folder.", textAlign: TextAlign.center, style: TextStyle(color: c.textMuted)),
          TextButton(
            onPressed: _wait > 0 ? null : _resend,
            child: Text(_wait > 0 ? 'Resend code in ${_wait}s' : 'Send a new code'),
          ),
          TextButton(onPressed: () => context.go('/login'), child: const Text('Back to sign in')),
        ],
      ),
    );
  }
}
