import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rolepilot_mobile/core/ui/emergency_pause.dart';
import 'package:rolepilot_mobile/features/applications/presentation/application_review_screen.dart';
import 'package:rolepilot_mobile/features/auth/presentation/login_screen.dart';
import 'package:rolepilot_mobile/features/home/presentation/home_screen.dart';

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
}
