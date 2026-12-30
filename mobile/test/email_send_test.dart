// Sending applications by email (web parity: EmailCard, ConfirmationPanel email mode, /applications/sent).
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rolepilot_mobile/features/applications/presentation/application_review_screen.dart';
import 'package:rolepilot_mobile/features/applications/presentation/email_card.dart';
import 'package:rolepilot_mobile/features/applications/presentation/sent_messages_screen.dart';

import 'helpers/fake_api.dart';
import 'widget_test.dart' show appJson, summaryJson;

const _email = {
  'from_address': 'ada@gmail.com', 'from_name': 'Ada Tester', 'to_address': 'careers@acme.example',
  'subject': 'Application for Senior Engineer — Ada Tester', 'subject_is_default': true, 'provider': 'smtp',
  'body': 'Dear Acme Hiring Team,\n\nI am excited…\n\n--\nAda Tester', 'attachment_name': 'Ada-Tester-CV-Acme.pdf',
};

Future<void> tall(WidgetTester tester) async {
  await tester.binding.setSurfaceSize(const Size(420, 3200));
  addTearDown(() => tester.binding.setSurfaceSize(null));
}

Widget card(FakeAdapter adapter, {String state = 'ready_for_review', String mode = 'manual_handoff', String? action}) => wrap(
    Scaffold(body: SingleChildScrollView(child: EmailCard(appId: 'a1', state: state, mode: mode, requiredAction: action))),
    fakeOverrides(adapter));

void main() {
  testWidgets('shows the exact email and saves an edited subject', (tester) async {
    await tall(tester);
    final adapter = FakeAdapter({
      'GET /applications/a1/email-preview': (_) => (200, {'available': true, 'reason': null, 'email': _email}),
      'PATCH /applications/a1/email': (_) => (200, {}),
    });
    await tester.pumpWidget(card(adapter));
    await tester.pumpAndSettle();
    expect(find.text('To careers@acme.example'), findsOneWidget);
    expect(find.text('Attached Ada-Tester-CV-Acme.pdf'), findsOneWidget);
    expect(tester.widget<FilledButton>(find.byKey(const Key('email-subject-save'))).onPressed, isNull);
    await tester.enterText(find.byKey(const Key('email-subject')), 'Senior Engineer application');
    await tester.pump();
    await tester.tap(find.byKey(const Key('email-subject-save')));
    await tester.pumpAndSettle();
    expect(adapter.calls.firstWhere((c) => c.method == 'PATCH').data, {'email_subject': 'Senior Engineer application'});
  });

  testWidgets('explains why email is not available', (tester) async {
    final adapter = FakeAdapter({
      'GET /applications/a1/email-preview': (_) =>
          (200, {'available': false, 'reason': 'Connect a mailbox in Mailboxes to send applications by email.', 'email': null}),
    });
    await tester.pumpWidget(card(adapter));
    await tester.pumpAndSettle();
    expect(find.textContaining('Connect a mailbox'), findsOneWidget);
  });

  testWidgets('an unclear send asks the user, and never resends on its own', (tester) async {
    final adapter = FakeAdapter({'POST /applications/a1/email-outcome': (_) => (200, appJson())});
    await tester.pumpWidget(card(adapter, state: 'outcome_unknown', mode: 'email', action: 'Check the Sent folder of ada@gmail.com'));
    await tester.pumpAndSettle();
    expect(find.textContaining('Check the Sent folder'), findsOneWidget);
    await tester.tap(find.byKey(const Key('email-not-sent')));
    await tester.pumpAndSettle();
    expect(adapter.calls.single.data, {'sent': false});
  });

  testWidgets('confirmation in email mode shows the email and the button says it sends', (tester) async {
    await tall(tester);
    final adapter = FakeAdapter({
      'GET /applications/app1': (_) => (200, appJson()),
      'POST /applications/app1/request-confirmation': (_) =>
          (200, {...summaryJson(), 'submission_mode': 'email', 'destination_domain': 'acme.example', 'email': _email}),
      'GET /applications/app1/email-preview': (_) => (200, {'available': true, 'reason': null, 'email': _email}),
    });
    await tester.pumpWidget(wrap(const ApplicationReviewScreen(id: 'app1'), fakeOverrides(adapter)));
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(find.text('Review final package'), 200, scrollable: find.byType(Scrollable).first);
    await tester.tap(find.text('Review final package'));
    await tester.pumpAndSettle();
    expect(find.text('Ada Tester <ada@gmail.com>'), findsOneWidget);
    expect(find.text('careers@acme.example'), findsOneWidget);
    expect(find.textContaining('Emailed from your mailbox'), findsOneWidget);
    await tester.scrollUntilVisible(find.byKey(const Key('confirm-submit')), 200, scrollable: find.byType(Scrollable).first);
    expect(find.text('Confirm and send email'), findsOneWidget);
    expect(tester.widget<FilledButton>(find.byKey(const Key('confirm-submit'))).onPressed, isNull);
  });

  testWidgets('sent messages list shows status and opens the exact email', (tester) async {
    await tall(tester);
    final adapter = FakeAdapter({
      'GET /sent-emails': (_) => (200, [
            {'id': 's1', 'application_id': 'a1', 'provider': 'smtp', 'from_address': 'ada@gmail.com',
              'to_address': 'careers@acme.example', 'subject': _email['subject'], 'attachment_name': _email['attachment_name'],
              'attachment_size': 4096, 'status': 'sent', 'error': null, 'created_at': '2026-12-30T10:00:00Z',
              'sent_at': '2026-12-30T10:00:05Z', 'employer': 'Acme', 'role': 'Senior Engineer', 'origin': 'pasted_link'},
          ]),
      'GET /sent-emails/s1': (_) => (200, {'body': 'Dear Acme Hiring Team,', 'message_id': '<rp.x@gmail.com>'}),
    });
    await tester.pumpWidget(wrap(const SentMessagesScreen(), fakeOverrides(adapter)));
    await tester.pumpAndSettle();
    expect(find.text('Sent'), findsOneWidget);
    expect(find.text('From a link'), findsOneWidget);
    expect(find.text('Download CV'), findsOneWidget);
    await tester.tap(find.byKey(const Key('show-s1')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('body-s1')), findsOneWidget);
  });
}
