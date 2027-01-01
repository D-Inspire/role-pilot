// Email verification (web parity: verify-email.test.tsx): sign-up and unverified sign-in both land on the code screen.
import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rolepilot_mobile/app.dart';
import 'package:rolepilot_mobile/core/network/api_client.dart';
import 'package:rolepilot_mobile/core/providers.dart';
import 'package:rolepilot_mobile/core/routing/router.dart';
import 'package:rolepilot_mobile/core/security/token_store.dart';
import 'package:rolepilot_mobile/features/auth/presentation/login_screen.dart';
import 'package:rolepilot_mobile/features/auth/presentation/verify_email_screen.dart';

import 'helpers/fake_api.dart';

const _tokens = {'access_token': 'a2', 'refresh_token': 'r2', 'token_type': 'bearer', 'expires_in': 900};

/// Launches the whole app signed out, so routing between login, sign-up and verification is exercised for real.
Future<(ProviderContainer, MemoryStorage)> launchSignedOut(WidgetTester tester, FakeAdapter adapter) async {
  await tester.binding.setSurfaceSize(const Size(420, 2000));
  addTearDown(() => tester.binding.setSurfaceSize(null));
  final storage = MemoryStorage()..data.clear();
  final tokens = TokenStore(storage);
  final dio = Dio(BaseOptions(baseUrl: 'http://test/api/v1'))..httpClientAdapter = adapter;
  final container = ProviderContainer(overrides: [
    tokenStoreProvider.overrideWithValue(tokens),
    readCacheProvider.overrideWithValue(NoCache()),
    biometricGateProvider.overrideWithValue(RecordingGate()),
    apiClientProvider.overrideWithValue(ApiClient(tokens, dio: dio)),
  ]);
  addTearDown(container.dispose);
  await tester.pumpWidget(UncontrolledProviderScope(container: container, child: const RolePilotApp(enablePush: false)));
  await tester.pumpAndSettle();
  return (container, storage);
}

String location(ProviderContainer c) => c.read(routerProvider).routerDelegate.currentConfiguration.uri.toString();


void main() {
  late FakeAdapter adapter;
  final verifyBodies = <Object?>[];

  setUp(() {
    verifyBodies.clear();
    adapter = FakeAdapter({
      'POST /auth/login': (_) => (403, {
            'error': {'code': 'email_not_verified', 'message': 'Please verify your email first.',
              'details': {'email': 'ada@example.com', 'dev_verification_code': '246810'}},
          }),
      'POST /auth/register': (_) => (201, {'id': 'u1', 'email': 'ada@example.com', 'email_verified': false,
            'dev_verification_code': '135790'}),
      'POST /auth/email/verify': (o) {
        verifyBodies.add(o.data);
        return (o.data as Map)['code'] == '246810'
            ? (200, _tokens)
            : (422, {'error': {'code': 'invalid_code', 'message': "That code isn't right."}});
      },
      'POST /auth/email/resend': (_) => (200, {'message': 'A new code is on its way.', 'retry_after_seconds': 60}),
    });
  });

  testWidgets('signing in unverified opens the code screen; the right code signs in', (tester) async {
    final (c, storage) = await launchSignedOut(tester, adapter);
    expect(location(c), '/welcome'); // launch animation → welcome when signed out
    await tester.tap(find.text('I already have an account'));
    await tester.pumpAndSettle();
    expect(find.byType(LoginScreen), findsOneWidget);
    await tester.enterText(find.byKey(const Key('email')), 'ada@example.com');
    await tester.enterText(find.byKey(const Key('password')), 'a-long-passphrase');
    await tester.tap(find.text('Sign in'));
    await tester.pumpAndSettle();
    expect(find.byType(VerifyEmailScreen), findsOneWidget);
    expect(find.text('Verify your email'), findsOneWidget);
    expect(find.textContaining('246810'), findsOneWidget); // development-only code notice
    expect(storage.data, isEmpty); // no tokens until verified

    await tester.enterText(find.byKey(const Key('verify-code')), '111111');
    await tester.tap(find.text('Verify email'));
    await tester.pumpAndSettle();
    expect(find.text("That code isn't right."), findsOneWidget);

    await tester.enterText(find.byKey(const Key('verify-code')), '246810');
    await tester.tap(find.text('Verify email'));
    await tester.pump();
    await tester.pumpAndSettle();
    expect(verifyBodies.last, {'email': 'ada@example.com', 'code': '246810', 'client': 'mobile'});
    expect(storage.data['rp_refresh'], 'r2');
    expect(c.read(authProvider), AuthStatus.signedIn);
    expect(location(c), '/onboarding');
  });

  testWidgets('sign-up goes to verification instead of signing in', (tester) async {
    tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
        const MethodChannel('flutter_timezone'), (call) async => 'Africa/Lagos');
    addTearDown(() => tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(const MethodChannel('flutter_timezone'), null));
    await launchSignedOut(tester, adapter);
    // Welcome: skip to the last slide, then "Get started" opens sign-up.
    await tester.tap(find.text('Skip'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Get started'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const Key('register-name')), 'Ada');
    await tester.enterText(find.byKey(const Key('register-email')), 'ada@example.com');
    await tester.enterText(find.byKey(const Key('register-password')), 'a-long-passphrase');
    await tester.tap(find.text('Create account'));
    await tester.pumpAndSettle();
    expect(find.byType(VerifyEmailScreen), findsOneWidget);
    expect(find.textContaining('135790'), findsOneWidget);
    expect(adapter.calls.map((r) => r.path), isNot(contains('/auth/login')));
  });

  testWidgets('resend unlocks after the cooldown', (tester) async {
    final (c, _) = await launchSignedOut(tester, adapter);
    c.read(routerProvider).go('/verify-email?email=ada%40example.com');
    await tester.pumpAndSettle();
    expect(find.text('Resend code in 60s'), findsOneWidget);
    await tester.pump(const Duration(seconds: 61));
    await tester.tap(find.text('Send a new code'));
    await tester.pumpAndSettle();
    expect(find.text('A new code is on its way.'), findsOneWidget);
    expect(adapter.calls.last.path, '/auth/email/resend');
  });
}
