import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rolepilot_mobile/core/ui/emergency_pause.dart';
import 'package:rolepilot_mobile/features/applications/presentation/application_review_screen.dart';
import 'package:rolepilot_mobile/features/auth/presentation/login_screen.dart';
import 'package:rolepilot_mobile/features/auth/presentation/password_screens.dart';
import 'package:rolepilot_mobile/features/home/presentation/home_screen.dart';
import 'package:rolepilot_mobile/features/review/presentation/draft_detail_screen.dart';
import 'package:rolepilot_mobile/features/services/presentation/services_screen.dart';

import 'helpers/fake_api.dart';

Map<String, dynamic> appJson() => {
      'id': 'app1', 'job_listing_id': 'job1', 'package_id': 'p1', 'state': 'ready_for_review',
      'destination_url': 'https://jobs.northwind.example/apply', 'destination_domain': 'jobs.northwind.example',
      'submission_mode': 'manual_handoff', 'external_application_id': null, 'submitted_at': null, 'outcome_status': 'none',
      'last_error_code': null, 'last_error_message': null, 'required_user_action': null, 'follow_up_at': null,
      'created_at': '2026-10-27T00:00:00Z', 'updated_at': '2026-10-27T00:00:00Z', 'events': [], 'listing': null,
      'package': {
        'id': 'p1', 'revision': 2, 'resume_asset_id': null, 'resume_text': '# Ada Tester', 'cover_letter_text': 'Dear team',
        'answers_json': [{'question': 'Work authorization?', 'answer': 'Yes', 'sensitive': true}],
        'requirement_matrix_json': [], 'unresolved_questions': [], 'checklist': [], 'attachments': [], 'risk_flags': [],
        'claim_validation': [], 'package_hash': 'a' * 64, 'status': 'ready_for_review', 'created_at': '2026-10-27T00:00:00Z',
      },
    };

Map<String, dynamic> summaryJson() => {
      'confirmation_id': 'c1', 'challenge': 'secret', 'expires_at': DateTime.now().add(const Duration(minutes: 10)).toIso8601String(),
      'job_id': 'job1', 'job_ref': 'J-101', 'employer': 'Northwind', 'role': 'Frontend Engineer',
      'location_eligibility': {'status': 'explicit_worldwide', 'employer_wording': 'Remote — Worldwide'},
      'destination_url': 'https://jobs.northwind.example/apply', 'destination_domain': 'jobs.northwind.example',
      'submission_mode': 'manual_handoff', 'package_revision': 2, 'package_hash': 'a' * 64, 'attachments_hash': 'b' * 64,
      'resume_text': '# Ada Tester', 'cover_letter_text': 'Dear team',
      'answers': [{'question': 'Work authorization?', 'answer': 'Yes', 'sensitive': true, 'status': 'needs_review', 'category': 'work_authorization'}],
      'declarations': [], 'attachments': [{'asset_id': 'x', 'filename': 'cv.pdf', 'content_hash': 'h', 'download_token': 't'}],
      'warnings': [], 'notice': 'Submitting discloses your personal data.',
    };

Map<String, dynamic> servicesJson({String? checkedAt}) => {
      'generated_at': '2026-11-08T10:00:00Z', 'last_checked_at': checkedAt,
      'mode': {'environment': 'development', 'integrations': 'sandbox'},
      'ai': {
        'configured_main': 'Google Gemini', 'first_ready': 'Groq', 'last_answered_by': 'Groq',
        'last_answered_at': '2026-11-08T09:59:00Z', 'calls_24h': 2, 'failures_24h': 1,
        'providers': [
          {'key': 'gemini', 'name': 'Google Gemini', 'role': 'main', 'model': 'gemini-2.5-flash', 'configured': true,
            'status': 'failing', 'detail': 'Key rejected (401)', 'calls_24h': 1, 'failures_24h': 1, 'avg_latency_ms': 900,
            'last_used_at': '2026-11-08T09:58:00Z'},
          {'key': 'groq', 'name': 'Groq', 'role': 'backup 1', 'model': 'llama', 'configured': true, 'status': 'healthy',
            'detail': 'Last call succeeded', 'calls_24h': 1, 'failures_24h': 0, 'avg_latency_ms': 300,
            'last_used_at': '2026-11-08T09:59:00Z'},
          {'key': 'openrouter', 'name': 'OpenRouter', 'role': 'backup 2', 'model': 'm', 'configured': false,
            'status': 'not_configured', 'detail': 'No key set - skipped', 'calls_24h': 0, 'failures_24h': 0,
            'avg_latency_ms': null, 'last_used_at': null},
        ],
      },
      'research': [
        {'key': 'hackernews', 'name': 'Hacker News', 'active': true, 'needs_key': false, 'configured': true,
          'status': 'healthy', 'detail': 'Search works (1 result)', 'sample_data': false},
        {'key': 'brave', 'name': 'Brave Search', 'active': false, 'needs_key': true, 'configured': false,
          'status': 'off', 'detail': 'Not in RESEARCH_PROVIDERS', 'sample_data': false},
      ],
      'social': [
        {'key': 'linkedin', 'name': 'LinkedIn', 'enabled': false, 'configured': false, 'status': 'connected',
          'detail': 'Simulator account connected', 'accounts': [{'display_name': 'Ada', 'sandbox': true}]},
      ],
      'jobs': [],
      'notifications': [{'key': 'email', 'name': 'Email (SMTP)', 'configured': false, 'status': 'not_configured',
        'detail': 'SMTP_HOST not set - email alerts off'}],
      'infrastructure': [{'key': 'database', 'name': 'Database', 'configured': true, 'status': 'healthy', 'detail': 'Responding'}],
    };

Future<void> tallPhone(WidgetTester tester) async {
  await tester.binding.setSurfaceSize(const Size(420, 2600));
  addTearDown(() => tester.binding.setSurfaceSize(null));
}

void main() {
  testWidgets('login validates input before calling the API', (tester) async {
    final adapter = FakeAdapter({});
    await tester.pumpWidget(wrap(const LoginScreen(), fakeOverrides(adapter)));
    await tester.tap(find.text('Sign in'));
    await tester.pump();
    expect(find.text('Enter a valid email'), findsOneWidget);
    expect(adapter.calls, isEmpty);
  });

  testWidgets('home shows dashboard cards and the emergency pause control', (tester) async {
    await tallPhone(tester);
    final adapter = FakeAdapter({
      'GET /dashboard': (_) => (200, dashboardJson()),
      'GET /publishing/policy': (_) => (200, policyJson()),
    });
    await tester.pumpWidget(wrap(const HomeScreen(), fakeOverrides(adapter)));
    await tester.pumpAndSettle();
    expect(find.text('Pause all automation'), findsOneWidget);
    expect(find.text('Awaiting approval'), findsOneWidget);
    expect(find.textContaining('J-101'), findsOneWidget);
  });

  testWidgets('emergency pause: two taps, biometric gated, reflects confirmed server state (MOB-002/004)', (tester) async {
    var paused = false;
    final gate = RecordingGate();
    final adapter = FakeAdapter({
      'GET /publishing/policy': (_) => (200, policyJson(paused: paused)),
      'GET /dashboard': (_) => (200, dashboardJson(paused: paused)),
      'POST /publishing/pause': (req) {
        paused = (req.data as Map)['paused'] as bool;
        return (200, policyJson(paused: paused));
      },
      'POST /jobs/pause': (_) => (200, {'paused': paused}),
    });
    await tester.pumpWidget(wrap(const Scaffold(body: EmergencyPauseButton()), fakeOverrides(adapter, gate: gate)));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('emergency-pause')));
    await tester.pumpAndSettle();
    expect(adapter.calls.where((c) => c.method == 'POST'), isEmpty); // nothing sent before confirmation
    await tester.tap(find.text('Pause everything'));
    await tester.pumpAndSettle();
    expect(gate.reasons, ['Pause automation']);
    expect(find.text('Automation paused — resume'), findsOneWidget);
  });

  testWidgets('denied biometric check sends nothing', (tester) async {
    final adapter = FakeAdapter({'GET /publishing/policy': (_) => (200, policyJson())});
    await tester.pumpWidget(wrap(const Scaffold(body: EmergencyPauseButton()), fakeOverrides(adapter, gate: RecordingGate(allow: false))));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('emergency-pause')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Pause everything'));
    await tester.pumpAndSettle();
    expect(adapter.calls.where((c) => c.method == 'POST'), isEmpty);
  });

  testWidgets('application confirm shows full package and stays disabled until reviewed (MOB-003)', (tester) async {
    await tallPhone(tester);
    final adapter = FakeAdapter({
      'GET /applications/app1': (_) => (200, appJson()),
      'POST /applications/app1/request-confirmation': (_) => (200, summaryJson()),
    });
    await tester.pumpWidget(wrap(const ApplicationReviewScreen(id: 'app1'), fakeOverrides(adapter)));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Review final package'));
    await tester.pumpAndSettle();
    for (final t in ['jobs.northwind.example', 'J-101 · Frontend Engineer', 'Northwind', 'cv.pdf', 'Work authorization?']) {
      await tester.scrollUntilVisible(find.textContaining(t).first, 200, scrollable: find.byType(Scrollable).first);
      expect(find.textContaining(t), findsWidgets);
    }
    await tester.scrollUntilVisible(find.byKey(const Key('confirm-submit')), 200, scrollable: find.byType(Scrollable).first);
    expect(tester.widget<FilledButton>(find.byKey(const Key('confirm-submit'))).onPressed, isNull);
    await tester.tap(find.byKey(const Key('reviewed-checkbox')));
    await tester.pump();
    expect(tester.widget<FilledButton>(find.byKey(const Key('confirm-submit'))).onPressed, isNotNull);
  });

  testWidgets('stale confirmation is rejected by the server and the reason is shown (MOB-008)', (tester) async {
    await tallPhone(tester);
    final adapter = FakeAdapter({
      'GET /applications/app1': (_) => (200, appJson()),
      'POST /applications/app1/request-confirmation': (_) => (200, summaryJson()),
      'POST /applications/app1/confirm-submit': (_) =>
          (422, {'error': {'code': 'package_changed', 'message': 'The package changed after it was presented — review it again'}}),
    });
    await tester.pumpWidget(wrap(const ApplicationReviewScreen(id: 'app1'), fakeOverrides(adapter)));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Review final package'));
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(find.byKey(const Key('reviewed-checkbox')), 200, scrollable: find.byType(Scrollable).first);
    await tester.tap(find.byKey(const Key('reviewed-checkbox')));
    await tester.pump();
    await tester.tap(find.byKey(const Key('confirm-submit')));
    await tester.pumpAndSettle();
    expect(find.textContaining('package changed'), findsOneWidget);
    final sent = adapter.calls.firstWhere((c) => c.path.endsWith('/confirm-submit'));
    expect((sent.data as Map)['package_hash'], 'a' * 64);
    expect((sent.data as Map)['destination_domain'], 'jobs.northwind.example');
    expect(sent.headers['Idempotency-Key'], 'confirm-c1');
  });

  testWidgets('API & Services shows the answering AI, failing keys and activity; health check calls the server', (tester) async {
    await tallPhone(tester);
    var checked = false;
    final adapter = FakeAdapter({
      'GET /system/services': (_) => (200, servicesJson(checkedAt: checked ? '2026-11-08T10:00:00Z' : null)),
      'POST /system/services/check': (_) {
        checked = true;
        return (200, servicesJson(checkedAt: '2026-11-08T10:00:00Z'));
      },
      'GET /system/activity': (req) => (200, {
            'items': [
              if (req.queryParameters['kind'] != 'events')
                {'at': '2026-11-08T09:59:00Z', 'kind': 'ai', 'service': 'Groq', 'action': 'draft generation',
                  'status': 'completed', 'detail': 'llama - 300 ms - 15 tokens'},
              if (req.queryParameters['kind'] != 'ai')
                {'at': '2026-11-08T09:00:00Z', 'kind': 'event', 'service': 'auth', 'action': 'login', 'status': null,
                  'detail': 'user'},
            ],
          }),
    });
    await tester.pumpWidget(wrap(const ServicesScreen(), fakeOverrides(adapter)));
    await tester.pumpAndSettle();

    expect(find.textContaining('No health check run yet.'), findsOneWidget);
    expect(find.text('Answering now'), findsOneWidget);
    expect(find.text('Failing'), findsOneWidget);
    expect(find.textContaining('Key rejected (401)'), findsOneWidget);
    expect(find.text('Not set up'), findsNWidgets(2)); // OpenRouter + email
    expect(find.text('Off'), findsOneWidget);
    await tester.scrollUntilVisible(find.text('Groq · draft generation'), 300, scrollable: find.byType(Scrollable).first);
    expect(find.text('Groq · draft generation'), findsOneWidget);
    expect(find.text('Auth · login'), findsOneWidget);

    await tester.tap(find.text('AI calls'));
    await tester.pumpAndSettle();
    expect(find.text('Auth · login'), findsNothing);

    await tester.scrollUntilVisible(find.text('Run health check'), -300, scrollable: find.byType(Scrollable).first);
    await tester.tap(find.text('Run health check'));
    await tester.pumpAndSettle();
    expect(adapter.calls.where((c) => c.method == 'POST' && c.path == '/system/services/check'), hasLength(1));
    await tester.scrollUntilVisible(find.textContaining('Last health check'), -300, scrollable: find.byType(Scrollable).first);
    expect(find.textContaining('Last health check'), findsOneWidget);
  });

  testWidgets('draft shows its real photo with credit; change sends only provider + id (photo parity)', (tester) async {
    await tallPhone(tester);
    final photo = {
      'status': 'attached', 'provider': 'openverse', 'id': 'p1', 'title': 'Python conference stage',
      'image_url': 'https://upload.wikimedia.org/p.jpg', 'thumbnail_url': 'https://api.openverse.org/v1/images/p1/thumb/',
      'page_url': 'https://commons.wikimedia.org/p', 'license': 'by', 'license_url': 'https://creativecommons.org/licenses/by/4.0/',
      'credit': 'Photo: "Python conference stage" by Jane Doe, CC BY via Wikimedia', 'requires_attribution': true,
      'selected': 'auto', 'alt': 'Python conference stage',
    };
    Map<String, dynamic> draft() => {
          'id': 'd1', 'topic_id': 't1', 'variant_group': 'g', 'platform': 'linkedin', 'category': 'explainer',
          'angle': 'Three practical implications', 'hook': 'A useful hook', 'content': 'Body', 'thread_parts': [],
          'hashtags': [], 'revision_number': 1, 'content_hash': 'h', 'risk_level': 'low', 'risk_flags': [],
          'verification_status': 'passed', 'verification_results': [], 'approval_requirement': 'manual_required',
          'status': 'needs_review', 'source_references': [], 'personal_references': [], 'generation_model': 'local',
          'prompt_version': 'v', 'tone': 't', 'length': 'medium', 'reading_level': 'p', 'audience': '', 'scheduled_at': null,
          'created_at': '2026-10-27T00:00:00Z', 'updated_at': '2026-10-27T00:00:00Z', 'character_count': null,
          'revisions': [], 'approvals': [], 'jobs': [], 'valid_approval_id': null, 'image': photo,
        };
    final adapter = FakeAdapter({
      'GET /drafts/d1': (_) => (200, draft()),
      'GET /drafts/d1/image/options': (_) => (200, {
            'query': 'python', 'providers': ['openverse'], 'note': null,
            'options': [
              {...photo, 'id': 'ok', 'title': 'Usable photo', 'usable': true},
              {...photo, 'id': 'nope', 'title': 'Blocked photo', 'usable': false},
            ],
          }),
      'PUT /drafts/d1/image': (_) => (200, draft()),
      'GET /approvals/queue': (_) => (200, {'drafts': [], 'applications': []}),
    });
    await tester.pumpWidget(wrap(const DraftDetailScreen(id: 'd1'), fakeOverrides(adapter)));
    await tester.pumpAndSettle();

    await tester.scrollUntilVisible(find.text('Change photo'), 300, scrollable: find.byType(Scrollable).first);
    expect(find.text('Real photo'), findsOneWidget);
    expect(find.text('Credit added to post'), findsOneWidget);
    expect(find.text(photo['credit']! as String), findsOneWidget);

    await tester.tap(find.text('Change photo'));
    await tester.pumpAndSettle();
    expect(find.bySemanticsLabel('Use photo: Blocked photo (not allowed on this platform)'), findsOneWidget);
    await tester.tap(find.bySemanticsLabel('Use photo: Blocked photo (not allowed on this platform)'));
    await tester.pumpAndSettle();
    expect(adapter.calls.where((c) => c.method == 'PUT'), isEmpty); // disabled option does nothing

    await tester.tap(find.bySemanticsLabel('Use photo: Usable photo'));
    await tester.pumpAndSettle();
    final put = adapter.calls.singleWhere((c) => c.method == 'PUT');
    expect(put.path, '/drafts/d1/image');
    expect(put.data, {'provider': 'openverse', 'id': 'ok'});
  });

  test('ago() gives short relative times', () {
    final now = DateTime.utc(2026, 11, 8, 12);
    expect(ago(null), '—');
    expect(ago('2026-11-08T11:59:30Z', now: now), 'just now');
    expect(ago('2026-11-08T11:15:00Z', now: now), '45 min ago');
    expect(ago('2026-11-08T09:00:00Z', now: now), '3 h ago');
    expect(ago('2026-11-06T12:00:00Z', now: now), '2 d ago');
  });

  testWidgets('login offers a forgot-password link', (tester) async {
    await tester.pumpWidget(wrap(const LoginScreen(), fakeOverrides(FakeAdapter({}))));
    expect(find.text('Forgot password?'), findsOneWidget);
  });

  testWidgets('forgot password sends the email and shows the generic reply + dev link (web parity)', (tester) async {
    final adapter = FakeAdapter({
      'POST /auth/password/forgot': (_) => (200, {'message': 'If an account exists, a link is on its way.', 'dev_reset_token': 't'}),
    });
    await tester.pumpWidget(wrap(const ForgotPasswordScreen(), fakeOverrides(adapter)));
    await tester.enterText(find.byKey(const Key('forgot-email')), 'ada@example.com');
    await tester.tap(find.text('Send reset link'));
    await tester.pumpAndSettle();
    expect(adapter.calls.single.data, {'email': 'ada@example.com'});
    expect(find.text('If an account exists, a link is on its way.'), findsOneWidget);
    expect(find.text('Choose a new password'), findsOneWidget);
  });

  testWidgets('reset password checks the repeat and sends the token from the link', (tester) async {
    await tallPhone(tester);
    final adapter = FakeAdapter({'POST /auth/password/reset': (_) => (200, {'message': 'Password updated.'})});
    await tester.pumpWidget(wrap(const ResetPasswordScreen(token: 'tok'), fakeOverrides(adapter)));
    expect(find.byKey(const Key('reset-token')), findsNothing); // token came from the link
    await tester.enterText(find.byKey(const Key('reset-password')), 'a-long-new-passphrase');
    await tester.enterText(find.byKey(const Key('reset-confirm')), 'different-passphrase');
    await tester.tap(find.text('Set new password'));
    await tester.pump();
    expect(find.text("Passwords don't match"), findsOneWidget);
    expect(adapter.calls, isEmpty);
    await tester.enterText(find.byKey(const Key('reset-confirm')), 'a-long-new-passphrase');
    await tester.tap(find.text('Set new password'));
    await tester.pumpAndSettle();
    expect(adapter.calls.single.data, {'token': 'tok', 'new_password': 'a-long-new-passphrase'});
    expect(find.text('Password updated.'), findsOneWidget);
  });

  testWidgets('change password shows a wrong current password without signing out', (tester) async {
    final adapter = FakeAdapter({
      'POST /auth/password/change': (_) => (422, {'error': {'code': 'wrong_password', 'message': 'Your current password is incorrect'}}),
    });
    final overrides = fakeOverrides(adapter);
    await tester.pumpWidget(wrap(const ChangePasswordScreen(), overrides));
    await tester.enterText(find.byKey(const Key('change-current')), 'nope');
    await tester.enterText(find.byKey(const Key('change-new')), 'a-long-new-passphrase');
    await tester.enterText(find.byKey(const Key('change-confirm')), 'a-long-new-passphrase');
    await tester.tap(find.widgetWithText(FilledButton, 'Change password'));
    await tester.pumpAndSettle();
    expect(adapter.calls.single.data, {'current_password': 'nope', 'new_password': 'a-long-new-passphrase'});
    expect(find.text('Your current password is incorrect'), findsOneWidget);
  });
}
