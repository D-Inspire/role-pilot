// End-to-end flow on a device/emulator (D.2.4):
//   welcome → login → approve draft → pause automation → review application → confirm (blocked when stale)
// → notification deep link.  Run: flutter test integration_test/app_flow_test.dart -d <device>
// It runs against a fake API (no network) so it is deterministic in CI.
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:integration_test/integration_test.dart';
import 'package:rolepilot_mobile/app.dart';
import 'package:rolepilot_mobile/core/providers.dart';
import 'package:rolepilot_mobile/core/routing/router.dart';

import '../test/helpers/fake_api.dart';
import '../test/widget_test.dart' show appJson, summaryJson;

Map<String, dynamic> draftJson(String status) => {
      'id': 'd1', 'topic_id': 't1', 'variant_group': 'g', 'platform': 'linkedin', 'category': 'explainer',
      'angle': 'Three practical implications', 'hook': 'A useful hook', 'content': 'Body [1]', 'thread_parts': [],
      'hashtags': [], 'revision_number': 1, 'content_hash': 'h', 'risk_level': 'low', 'risk_flags': [],
      'verification_status': 'passed', 'verification_results': [], 'approval_requirement': 'manual_required',
      'status': status, 'source_references': [], 'personal_references': [], 'generation_model': 'local',
      'prompt_version': 'v', 'tone': 't', 'length': 'medium', 'reading_level': 'p', 'audience': '', 'scheduled_at': null,
      'created_at': '2026-10-27T00:00:00Z', 'updated_at': '2026-10-27T00:00:00Z',
      'character_count': {'total': 20, 'limit': 3000, 'parts': 1, 'max_part': 20},
      'revisions': [], 'approvals': [], 'jobs': [], 'valid_approval_id': null,
    };

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  testWidgets('core mobile flow', (tester) async {
    var draftStatus = 'needs_review';
    var paused = false;
    final adapter = FakeAdapter({
      'POST /auth/login': (_) => (200, {'access_token': 'a', 'refresh_token': 'r', 'token_type': 'bearer', 'expires_in': 900}),
      'GET /dashboard': (_) => (200, dashboardJson(paused: paused)),
      'GET /publishing/policy': (_) => (200, policyJson(paused: paused)),
      'GET /approvals/queue': (_) => (200, {'drafts': [draftJson(draftStatus)], 'applications': []}),
      'GET /drafts/d1': (_) => (200, draftJson(draftStatus)),
      'POST /drafts/d1/approve': (_) {
        draftStatus = 'approved';
        return (200, {'id': 'ap1', 'decision': 'approved'});
      },
      'POST /publishing/pause': (req) {
        paused = (req.data as Map)['paused'] as bool;
        return (200, policyJson(paused: paused));
      },
      'POST /jobs/pause': (_) => (200, {}),
      'GET /applications/app1': (_) => (200, appJson()),
      'POST /applications/app1/request-confirmation': (_) => (200, summaryJson()),
      'POST /applications/app1/confirm-submit': (_) =>
          (422, {'error': {'code': 'confirmation_expired', 'message': 'Confirmation expired — request a new one and review again'}}),
      'POST /auth/logout': (_) => (200, {'message': 'ok'}),
    });
    final gate = RecordingGate();
    final overrides = fakeOverrides(adapter, gate: gate);
    final container = ProviderContainer(overrides: overrides);
    await container.read(tokenStoreProvider).clear(); // start signed out
    await tester.pumpWidget(UncontrolledProviderScope(container: container, child: const RolePilotApp(enablePush: false)));
    await tester.pumpAndSettle();

    // Launch animation → welcome → sign in
    await tester.tap(find.text('I already have an account'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const Key('email')), 'demo@example.com');
    await tester.enterText(find.byKey(const Key('password')), 'demo-password-123');
    await tester.tap(find.text('Sign in'));
    await tester.pumpAndSettle();
    // The emergency pause sits below the greeting hero on Home.
    await tester.scrollUntilVisible(find.text('Pause all automation'), 200, scrollable: find.byType(Scrollable).first);
    expect(find.text('Pause all automation'), findsOneWidget);

    // Approve a draft (biometric-gated)
    await tester.tap(find.text('Review'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('A useful hook'));
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(find.text('Approve revision 1'), 200, scrollable: find.byType(Scrollable).first);
    await tester.tap(find.text('Approve revision 1'));
    await tester.pumpAndSettle();
    expect(gate.reasons, contains('Approve this post'));
    expect(adapter.calls.any((c) => c.path == '/drafts/d1/approve'), isTrue);

    // Pause automation from Home
    container.read(routerProvider).go('/home');
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.byKey(const Key('emergency-pause')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('emergency-pause')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Pause everything'));
    await tester.pumpAndSettle();
    expect(find.text('Automation paused — resume'), findsOneWidget);

    // Review an application; stale confirmation is rejected by the server
    container.read(routerProvider).push('/applications/app1');
    await tester.pumpAndSettle();
    tester.state<ScaffoldMessengerState>(find.byType(ScaffoldMessenger).first).clearSnackBars();
    await tester.pumpAndSettle();
    final reviewButton = find.widgetWithText(FilledButton, 'Review final package');
    await tester.scrollUntilVisible(reviewButton, 200, scrollable: find.byType(Scrollable).first);
    await tester.ensureVisible(reviewButton);
    await tester.pumpAndSettle();
    await tester.tap(reviewButton);
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(find.byKey(const Key('reviewed-checkbox')), 300, scrollable: find.byType(Scrollable).first);
    await tester.tap(find.byKey(const Key('reviewed-checkbox')));
    await tester.pump();
    await tester.ensureVisible(find.byKey(const Key('confirm-submit')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('confirm-submit')));
    await tester.pumpAndSettle();
    expect(adapter.calls.map((c) => '${c.method} ${c.path}'), contains('POST /applications/app1/confirm-submit'));
    expect(find.textContaining('Confirmation expired'), findsOneWidget);

    // Notification deep link
    container.read(routerProvider).go('/home');
    await tester.pumpAndSettle();
    final router = GoRouter.of(tester.element(find.byType(Scaffold).first));
    router.push('/applications/app1');
    await tester.pumpAndSettle();
    expect(find.text('Application'), findsOneWidget);
  });
}
