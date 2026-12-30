// Connected mailboxes (web parity: /settings/mailboxes, PRD v1.2 Phase 3). Nothing is sent from this screen.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rolepilot_mobile/features/more/presentation/mailboxes_screen.dart';

import 'helpers/fake_api.dart';

Map<String, dynamic> accountsJson({List<Map<String, dynamic>> accounts = const [], String? applicantEmail, bool gmailApp = false}) => {
      'accounts': accounts,
      'applicant_email': applicantEmail,
      'apps': {
        'gmail': {'configured': gmailApp, 'client_id_hint': gmailApp ? '1234….com' : null, 'tenant': null},
        'microsoft': {'configured': false, 'client_id_hint': null, 'tenant': null},
      },
    };

Map<String, dynamic> guideJson() => {
      'recommended': 'smtp',
      'smtp': {
        'summary': 'Works for Gmail, Yahoo…',
        'steps': [{'text': 'Create an app password.', 'url': null}],
        'presets': [
          {'key': 'gmail', 'label': 'Gmail / Google Workspace', 'host': 'smtp.gmail.com', 'port': 587, 'security': 'starttls',
            'two_step_url': 'https://myaccount.google.com/signinoptions/twosv',
            'app_password_url': 'https://myaccount.google.com/apppasswords', 'note': ''},
        ],
      },
      'gmail': {'title': 'Gmail', 'summary': 'Own Google app', 'redirect_uri': 'https://api.example/api/v1/mail-accounts/oauth/gmail/callback',
        'scopes': ['https://www.googleapis.com/auth/gmail.send'],
        'steps': [{'text': 'Create an OAuth client.', 'url': 'https://console.cloud.google.com/auth/clients'}]},
      'microsoft': {'title': 'Outlook', 'summary': 'Own Entra app', 'redirect_uri': 'https://api.example/api/v1/mail-accounts/oauth/microsoft/callback',
        'scopes': ['Mail.Send'], 'steps': []},
    };

Future<void> tall(WidgetTester tester) async {
  await tester.binding.setSurfaceSize(const Size(420, 3200));
  addTearDown(() => tester.binding.setSurfaceSize(null));
}

void main() {
  testWidgets('connects an app-password mailbox with the preset server', (tester) async {
    await tall(tester);
    final adapter = FakeAdapter({
      'GET /mail-accounts': (_) => (200, accountsJson()),
      'GET /mail-accounts/setup': (_) => (200, guideJson()),
      'POST /mail-accounts/smtp': (_) => (201, {}),
    });
    await tester.pumpWidget(wrap(const MailboxesScreen(), fakeOverrides(adapter)));
    await tester.pumpAndSettle();
    expect(find.text('Create an app password'), findsOneWidget);
    expect(tester.widget<FilledButton>(find.byKey(const Key('smtp-save'))).onPressed, isNull);
    await tester.enterText(find.byKey(const Key('smtp-email')), 'ada@gmail.com');
    await tester.enterText(find.byKey(const Key('smtp-password')), 'abcd efgh ijkl mnop');
    await tester.pump();
    await tester.tap(find.byKey(const Key('smtp-save')));
    await tester.pumpAndSettle();
    final body = adapter.calls.firstWhere((c) => c.path == '/mail-accounts/smtp').data as Map<String, dynamic>;
    expect(body, containsPair('host', 'smtp.gmail.com'));
    expect(body, containsPair('port', 587));
    expect(body, containsPair('security', 'starttls'));
    expect(body, containsPair('password', 'abcd efgh ijkl mnop'));
  });

  testWidgets('Gmail setup shows console steps and the redirect URI, then saves the user\'s own app', (tester) async {
    await tall(tester);
    final adapter = FakeAdapter({
      'GET /mail-accounts': (_) => (200, accountsJson()),
      'GET /mail-accounts/setup': (_) => (200, guideJson()),
      'PUT /mail-accounts/apps/gmail': (_) => (200, {'message': 'Saved.'}),
    });
    await tester.pumpWidget(wrap(const MailboxesScreen(), fakeOverrides(adapter)));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Gmail'));
    await tester.pumpAndSettle();
    expect(find.text('https://api.example/api/v1/mail-accounts/oauth/gmail/callback'), findsOneWidget);
    expect(find.text('Open'), findsOneWidget);
    await tester.enterText(find.byKey(const Key('oauth-client-id')), '123.apps.googleusercontent.com');
    await tester.enterText(find.byKey(const Key('oauth-client-secret')), 'GOCSPX-x');
    await tester.pump();
    await tester.tap(find.byKey(const Key('oauth-save')));
    await tester.pumpAndSettle();
    expect(adapter.calls.firstWhere((c) => c.method == 'PUT').data,
        {'client_id': '123.apps.googleusercontent.com', 'client_secret': 'GOCSPX-x', 'tenant': null});
  });

  testWidgets('connected mailbox shows status, the CV mismatch and the OAuth return banner', (tester) async {
    await tall(tester);
    final adapter = FakeAdapter({
      'GET /mail-accounts': (_) => (200, accountsJson(applicantEmail: 'ada@personal.example', accounts: [
            {'id': 'm1', 'provider': 'gmail', 'email_address': 'ada@gmail.com', 'display_name': 'Ada', 'smtp_host': null,
              'smtp_port': null, 'smtp_security': null, 'status': 'expired', 'is_default': true, 'last_verified_at': null,
              'last_error': 'The mailbox sign-in expired.', 'created_at': '2026-12-30T00:00:00Z'},
          ])),
      'GET /mail-accounts/setup': (_) => (200, guideJson()),
      'PUT /profile/applicant': (_) => (200, {}),
    });
    await tester.pumpWidget(wrap(const MailboxesScreen(connected: 'gmail', email: 'ada@gmail.com'), fakeOverrides(adapter)));
    await tester.pumpAndSettle();
    expect(find.text('Connected ada@gmail.com. Nothing was sent.'), findsOneWidget);
    expect(find.text('Needs reconnecting'), findsOneWidget);
    expect(find.textContaining('Your CV shows ada@personal.example'), findsOneWidget);
    await tester.tap(find.byKey(const Key('use-on-cv-m1')));
    await tester.pumpAndSettle();
    expect(adapter.calls.firstWhere((c) => c.path == '/profile/applicant').data, {'values': {'email': 'ada@gmail.com'}});
  });
}
