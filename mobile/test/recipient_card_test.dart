// Choosing who an application is emailed to (web parity: RecipientCard, MAIL-002…004).
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rolepilot_mobile/features/applications/presentation/recipient_card.dart';

import 'helpers/fake_api.dart';

Map<String, dynamic> infoJson({String? current, String? source, bool editable = true}) => {
      'recipient_email': current, 'recipient_source': source, 'signals': [], 'suggested': 'careers@acme.example',
      'editable': editable,
      'candidates': [
        {'email': 'careers@acme.example', 'source': 'extracted', 'excerpt': 'send your CV to careers@acme.example',
          'obfuscated': false, 'signals': []},
        {'email': 'acme.jobs@gmail.com', 'source': 'extracted', 'excerpt': 'or acme.jobs@gmail.com', 'obfuscated': false,
          'signals': [{'code': 'free_mail', 'severity': 'warning', 'detail': 'This is a personal gmail.com address'}]},
      ],
    };

Widget card(FakeAdapter adapter) =>
    wrap(const Scaffold(body: SingleChildScrollView(child: RecipientCard(appId: 'a1'))), fakeOverrides(adapter));

void main() {
  testWidgets('offers addresses from the job with warnings, and saves the one the user picks', (tester) async {
    await tester.binding.setSurfaceSize(const Size(420, 1600));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    var chosen = false;
    final adapter = FakeAdapter({
      'GET /applications/a1/recipient-candidates': (_) =>
          (200, chosen ? infoJson(current: 'careers@acme.example', source: 'extracted') : infoJson()),
      'PATCH /applications/a1/email': (_) {
        chosen = true;
        return (200, infoJson(current: 'careers@acme.example', source: 'extracted'));
      },
    });
    await tester.pumpWidget(card(adapter));
    await tester.pumpAndSettle();
    expect(find.textContaining('No recipient chosen'), findsOneWidget);
    expect(find.text('Suggested'), findsOneWidget);
    expect(find.textContaining('personal gmail.com address'), findsOneWidget);
    await tester.tap(find.byKey(const Key('use-careers@acme.example')));
    await tester.pumpAndSettle();
    final call = adapter.calls.firstWhere((c) => c.method == 'PATCH');
    expect(call.data, {'recipient_email': 'careers@acme.example'});
    expect(find.byKey(const Key('recipient-current')), findsOneWidget);
    expect(find.text('found in the job post'), findsOneWidget);
  });

  testWidgets('a rejected typed address shows the server reason', (tester) async {
    final adapter = FakeAdapter({
      'GET /applications/a1/recipient-candidates': (_) => (200, infoJson()),
      'PATCH /applications/a1/email': (_) =>
          (422, {'error': {'code': 'no_reply_recipient', 'message': "That's a no-reply address"}}),
    });
    await tester.pumpWidget(card(adapter));
    await tester.pumpAndSettle();
    expect(tester.widget<FilledButton>(find.byKey(const Key('recipient-save'))).onPressed, isNull);
    await tester.enterText(find.byKey(const Key('recipient-typed')), 'noreply@acme.example');
    await tester.pump();
    await tester.tap(find.byKey(const Key('recipient-save')));
    await tester.pumpAndSettle();
    expect(find.text("That's a no-reply address"), findsOneWidget);
  });

  testWidgets('locked applications show the recipient without editing controls', (tester) async {
    final adapter = FakeAdapter({
      'GET /applications/a1/recipient-candidates': (_) => (200, infoJson(current: 'careers@acme.example', source: 'user', editable: false)),
    });
    await tester.pumpWidget(card(adapter));
    await tester.pumpAndSettle();
    expect(find.text('entered by you'), findsOneWidget);
    expect(find.byKey(const Key('recipient-typed')), findsNothing);
    expect(find.text('Use this'), findsNothing);
  });
}
