// Apply from link (web parity: /jobs/import) and the Android share-sheet entry (LINK-009).
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rolepilot_mobile/core/share/share_intake.dart';
import 'package:rolepilot_mobile/features/jobs/presentation/link_import_screen.dart';

import 'helpers/fake_api.dart';

Map<String, dynamic> previewJson({String risk = 'low', Map<String, dynamic>? existing}) => {
      'status': 'ready', 'reason': null, 'message': null, 'url': 'https://careers.acme.example/j/1',
      'canonical_url': 'https://careers.acme.example/j/1', 'extraction_method': 'jsonld',
      'fields': {
        'title': 'Senior Python Engineer', 'employer': 'Acme', 'location_text': 'Remote · Worldwide',
        'employment_type': 'FULL_TIME', 'compensation_text': null, 'apply_url': 'https://careers.acme.example/j/1',
        'description_excerpt': 'We build payments.', 'description_chars': 1800,
      },
      'field_sources': {'title': 'jsonld', 'employer': 'jsonld'},
      'requirements_required': ['3+ years of Python'], 'requirements_preferred': ['Kubernetes'],
      'skills_required': ['Python'], 'remote_status': 'remote', 'eligibility_status': 'explicit_worldwide',
      'eligibility_text': 'Worldwide', 'risk_level': risk,
      'risk_flags': risk == 'high' ? [{'code': 'upfront_payment', 'detail': 'Asks for an upfront fee'}] : [],
      'injection_suspected': false, 'existing': existing,
    };

Future<void> tall(WidgetTester tester) async {
  await tester.binding.setSurfaceSize(const Size(420, 3000));
  addTearDown(() => tester.binding.setSurfaceSize(null));
}

void main() {
  test('shared text becomes an Apply-from-link route with just the URL', () {
    expect(ShareIntake.routeFor('Senior Engineer at Acme https://jobs.acme.example/1?ref=li via LinkedIn'),
        '/jobs-import?url=${Uri.encodeQueryComponent('https://jobs.acme.example/1?ref=li')}');
    expect(ShareIntake.routeFor('(see https://x.example/job).'), '/jobs-import?url=${Uri.encodeQueryComponent('https://x.example/job')}');
    expect(ShareIntake.routeFor('no link here'), isNull);
    expect(ShareIntake.routeFor(null), isNull);
  });

  testWidgets('reads the link, shows what was found, and drafts with the user\'s corrections', (tester) async {
    await tall(tester);
    final adapter = FakeAdapter({
      'POST /jobs/import-link/preview': (_) => (200, previewJson()),
      'POST /jobs/import-link': (_) => (201, {
            'job_id': 'j1', 'ref_number': 101, 'application_id': 'app1', 'application_state': 'ready_for_review',
            'reused': false, 'overrides_applied': true, 'message': 'Drafting…', 'import_id': 'i1',
          }),
      'GET /jobs/import-link/history': (_) => (200, []),
    });
    await tester.pumpWidget(wrap(const LinkImportScreen(initialUrl: 'https://careers.acme.example/j/1'), fakeOverrides(adapter)));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('link-read')));
    await tester.pumpAndSettle();
    expect(find.text('Senior Python Engineer'), findsOneWidget);
    expect(find.text('• 3+ years of Python'), findsOneWidget);
    expect(find.text('• Kubernetes (preferred)'), findsOneWidget);
    await tester.enterText(find.byKey(const Key('link-field-compensation_text')), 'USD 100k');
    await tester.pump();
    await tester.tap(find.byKey(const Key('link-draft')));
    await tester.pumpAndSettle();
    final call = adapter.calls.firstWhere((c) => c.path == '/jobs/import-link');
    final body = call.data as Map<String, dynamic>;
    expect(body['url'], 'https://careers.acme.example/j/1');
    expect(body['prepare'], true);
    expect(body['overrides'], {'compensation_text': 'USD 100k'});
    expect(call.headers['Idempotency-Key'], endsWith('-draft'));
  });

  testWidgets('asks for the job text when the page cannot be read', (tester) async {
    await tall(tester);
    final adapter = FakeAdapter({
      'POST /jobs/import-link/preview': (_) => (200, {
            'status': 'needs_text', 'reason': 'login_required', 'url': 'u', 'canonical_url': 'u',
            'message': 'linkedin.com only shows jobs to signed-in users.',
          }),
      'GET /jobs/import-link/history': (_) => (200, []),
    });
    await tester.pumpWidget(wrap(const LinkImportScreen(initialUrl: 'https://www.linkedin.com/jobs/view/1'), fakeOverrides(adapter)));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('link-read')));
    await tester.pumpAndSettle();
    expect(find.textContaining('only shows jobs to signed-in users'), findsOneWidget);
    expect(find.byKey(const Key('link-text')), findsOneWidget);
    expect(find.byKey(const Key('link-draft')), findsNothing);
  });

  testWidgets('a high-risk listing needs an explicit acknowledgement before drafting', (tester) async {
    await tall(tester);
    final adapter = FakeAdapter({
      'POST /jobs/import-link/preview': (_) => (200, previewJson(risk: 'high')),
      'GET /jobs/import-link/history': (_) => (200, []),
    });
    await tester.pumpWidget(wrap(const LinkImportScreen(initialUrl: 'https://x.example/j'), fakeOverrides(adapter)));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('link-read')));
    await tester.pumpAndSettle();
    expect(find.textContaining('Asks for an upfront fee'), findsOneWidget);
    expect(tester.widget<FilledButton>(find.byKey(const Key('link-draft'))).onPressed, isNull);
    await tester.tap(find.byKey(const Key('link-ack-risk')));
    await tester.pump();
    expect(tester.widget<FilledButton>(find.byKey(const Key('link-draft'))).onPressed, isNotNull);
  });
}
