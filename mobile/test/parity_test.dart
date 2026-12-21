// Web ↔ mobile parity: every web operation is available in the app with the same API calls.
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rolepilot_mobile/features/applications/presentation/document_preview.dart';
import 'package:rolepilot_mobile/features/applications/presentation/export_panel.dart';
import 'package:rolepilot_mobile/features/auth/presentation/login_screen.dart';
import 'package:rolepilot_mobile/features/auth/presentation/register_screen.dart';
import 'package:rolepilot_mobile/features/knowledge/presentation/knowledge_screen.dart';
import 'package:rolepilot_mobile/features/jobs/presentation/job_settings_screens.dart';
import 'package:rolepilot_mobile/features/more/presentation/more_screens.dart';
import 'package:rolepilot_mobile/features/studio/presentation/studio_screen.dart';

import 'helpers/fake_api.dart';

Future<void> tall(WidgetTester tester) async {
  await tester.binding.setSurfaceSize(const Size(420, 3000));
  addTearDown(() => tester.binding.setSurfaceSize(null));
}

Map<String, dynamic> jobJson({String status = 'outcome_unknown'}) => {
      'id': 'pj1', 'draft_id': 'd1', 'platform': 'linkedin', 'status': status, 'trigger': 'manual', 'revision_number': 2,
      'attempt_count': 1, 'scheduled_at': '2026-11-10T09:00:00Z', 'published_at': null, 'created_at': '2026-11-10T08:00:00Z',
      'external_url': null, 'external_post_id': null, 'connected_account_id': 'a1', 'last_error_message': 'Timed out',
      'last_error_code': null, 'last_error_category': null,
    };

Map<String, dynamic> sourceJson({String terms = 'pending'}) => {
      'id': 's1', 'provider_key': 'remotive', 'display_name': 'Remotive', 'connector_type': 'api', 'enabled': false, 'paused': false,
      'health_status': 'unknown', 'authorization_status': 'not_required', 'terms_review_status': terms, 'terms_review_notes': null,
      'terms_reviewed_at': null, 'terms_url': null, 'capabilities_json': {'search': true}, 'rate_limit_policy': {},
      'last_success_at': null, 'last_error_at': null, 'last_error_code': null,
    };

void main() {
  onboardingTests();

  testWidgets('create account validates, then registers with the device timezone', (tester) async {
    await tall(tester);
    final adapter = FakeAdapter({
      'POST /auth/register': (_) => (201, {'id': 'u1', 'email': 'ada@example.com', 'email_verified': true}),
      'POST /auth/login': (_) => (200, {'access_token': 'a', 'refresh_token': 'r', 'token_type': 'bearer', 'expires_in': 900}),
    });
    tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
        const MethodChannel('flutter_timezone'), (call) async => 'Africa/Lagos');
    addTearDown(() => tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(const MethodChannel('flutter_timezone'), null));
    await tester.pumpWidget(wrap(const RegisterScreen(), fakeOverrides(adapter)));
    await tester.tap(find.text('Create account'));
    await tester.pump();
    expect(find.text('Your name is required'), findsOneWidget);
    expect(adapter.calls, isEmpty);

    await tester.enterText(find.byKey(const Key('register-name')), 'Ada');
    await tester.enterText(find.byKey(const Key('register-email')), 'ada@example.com');
    await tester.enterText(find.byKey(const Key('register-password')), 'short');
    await tester.tap(find.text('Create account'));
    await tester.pump();
    expect(find.text('Use at least 12 characters'), findsOneWidget);

    await tester.enterText(find.byKey(const Key('register-password')), 'a-long-passphrase');
    await tester.tap(find.text('Create account'));
    await tester.pumpAndSettle();
    final register = adapter.calls.firstWhere((c) => c.path == '/auth/register');
    expect(register.data, {'display_name': 'Ada', 'email': 'ada@example.com', 'password': 'a-long-passphrase', 'timezone': 'Africa/Lagos'});
    expect(adapter.calls.map((c) => c.path), contains('/auth/login'));
  });

  testWidgets('connecting an account from the app asks the server to return to the app', (tester) async {
    await tall(tester);
    final adapter = FakeAdapter({
      'GET /integrations': (_) => (200, {
            'platforms': [
              {'platform': 'linkedin', 'available': true, 'mode': 'sandbox', 'capability_flag_enabled': true,
                'required_permissions': ['w_member_social'], 'notes': 'Sandbox'},
            ],
            'accounts': [],
          }),
      'POST /integrations/linkedin/connect': (_) => (200, {'authorization_url': 'http://test/authorize', 'platform': 'linkedin'}),
    });
    await tester.pumpWidget(wrap(const AccountsScreen(connected: 'linkedin'), fakeOverrides(adapter)));
    await tester.pumpAndSettle();
    expect(find.text('Connected linkedin.'), findsOneWidget);
    await tester.tap(find.text('Connect'));
    await tester.pumpAndSettle();
    final connect = adapter.calls.firstWhere((c) => c.path == '/integrations/linkedin/connect');
    expect(connect.queryParameters, {'client': 'mobile'});
  });

  testWidgets('a user can save their own developer app credentials (web parity)', (tester) async {
    await tall(tester);
    final adapter = FakeAdapter({
      'GET /integrations': (_) => (200, {
            'platforms': [
              {'platform': 'linkedin', 'available': true, 'mode': 'sandbox', 'capability_flag_enabled': false,
                'required_permissions': ['w_member_social'], 'notes': 'Member posting',
                'own_app': {'configured': false, 'client_id_hint': null, 'has_secret': false},
                'shared_app_configured': false, 'redirect_uri': 'https://api.example/api/v1/integrations/linkedin/callback',
                'developer_portal': 'https://www.linkedin.com/developers/apps',
                'credential_labels': {'client_id': 'Client ID', 'client_secret': 'Client secret'}},
            ],
            'accounts': [],
          }),
      'PUT /integrations/linkedin/app-credentials': (_) => (200, {'message': 'Saved.'}),
    });
    await tester.pumpWidget(wrap(const AccountsScreen(), fakeOverrides(adapter)));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Use my own app'));
    await tester.pumpAndSettle();
    expect(find.textContaining('/integrations/linkedin/callback'), findsOneWidget);
    await tester.enterText(find.widgetWithText(TextField, 'Client ID'), 'my-client');
    await tester.enterText(find.widgetWithText(TextFormField, 'Client secret'), 'my-secret');
    await tester.pump();
    await tester.ensureVisible(find.text('Save credentials'));
    await tester.tap(find.text('Save credentials'));
    await tester.pumpAndSettle();
    expect(adapter.calls.firstWhere((c) => c.method == 'PUT').data, {'client_id': 'my-client', 'client_secret': 'my-secret'});
  });

  testWidgets('published posts can resolve an unknown outcome (web parity)', (tester) async {
    await tall(tester);
    final adapter = FakeAdapter({
      'GET /publishing/jobs': (_) => (200, [jobJson()]),
      'POST /publishing/jobs/pj1/resolve': (_) => (200, jobJson(status: 'published')),
    });
    await tester.pumpWidget(wrap(const PublishedScreen(), fakeOverrides(adapter)));
    await tester.pumpAndSettle();
    expect(find.text('Timed out'), findsOneWidget);
    await tester.tap(find.text('It was published'));
    await tester.pumpAndSettle();
    expect(adapter.calls.firstWhere((c) => c.path == '/publishing/jobs/pj1/resolve').data, {'outcome': 'published'});
  });

  testWidgets('a job source can only be approved with review notes', (tester) async {
    await tall(tester);
    final adapter = FakeAdapter({
      'GET /jobs/sources': (_) => (200, [sourceJson()]),
      'GET /jobs/search-runs': (_) => (200, []),
      'POST /jobs/sources/s1/terms-review': (_) => (200, sourceJson(terms: 'approved')),
    });
    await tester.pumpWidget(wrap(const JobSourcesScreen(), fakeOverrides(adapter)));
    await tester.pumpAndSettle();
    final approve = find.widgetWithText(OutlinedButton, 'Record approval');
    expect(tester.widget<OutlinedButton>(approve).onPressed, isNull);
    await tester.enterText(find.widgetWithText(TextField, 'Terms review notes'), 'Checked API terms and quotas');
    await tester.pump();
    await tester.tap(approve);
    await tester.pumpAndSettle();
    expect(adapter.calls.firstWhere((c) => c.path == '/jobs/sources/s1/terms-review').data,
        {'status': 'approved', 'notes': 'Checked API terms and quotas'});
  });

  testWidgets('content studio filters drafts by status', (tester) async {
    final adapter = FakeAdapter({'GET /drafts': (_) => (200, [])});
    await tester.pumpWidget(wrap(const StudioScreen(), fakeOverrides(adapter)));
    await tester.pumpAndSettle();
    expect(find.textContaining('No drafts'), findsOneWidget);
    await tester.tap(find.text('All').first);
    await tester.pumpAndSettle();
    await tester.tap(find.text('needs review').last);
    await tester.pumpAndSettle();
    expect(adapter.calls.last.queryParameters, {'status': 'needs_review'});
  });

  testWidgets('applicant details offers CV suggestions and saves only changed fields', (tester) async {
    await tall(tester);
    Map<String, dynamic> field(String key, String label, String group, {String value = '', String? suggestion}) => {
          'key': key, 'label': label, 'group': group, 'multiline': false, 'hint': '', 'sensitive': false,
          'value': value, 'suggestion': suggestion,
        };
    final form = {
      'groups': [{'key': 'personal', 'label': 'Personal details'}, {'key': 'links', 'label': 'Online profiles'}],
      'fields': [
        field('full_name', 'Full name', 'personal', value: 'Ada'),
        field('email', 'Email', 'personal', suggestion: 'ada@example.com'),
        field('github_url', 'GitHub', 'links'),
      ],
      'completed': 1, 'total': 3,
    };
    final adapter = FakeAdapter({
      'GET /profile/applicant': (_) => (200, form),
      'PUT /profile/applicant': (_) => (200, form),
    });
    await tester.pumpWidget(wrap(const ApplicantScreen(), fakeOverrides(adapter)));
    await tester.pumpAndSettle();
    expect(find.textContaining('Found in your CV: Email'), findsOneWidget);
    await tester.tap(find.text('Use details from my CV'));
    await tester.pump();
    await tester.enterText(find.widgetWithText(TextField, 'GitHub'), 'https://github.com/ada');
    await tester.pump();
    await tester.ensureVisible(find.text('Save details'));
    await tester.tap(find.text('Save details'));
    await tester.pumpAndSettle();
    expect(adapter.calls.firstWhere((c) => c.method == 'PUT' && c.path == '/profile/applicant').data,
        {'values': {'email': 'ada@example.com', 'github_url': 'https://github.com/ada'}});
  });

  testWidgets('apply manually requests a PDF link and copies the cover letter and answers', (tester) async {
    await tall(tester);
    final copied = <String>[];
    tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(SystemChannels.platform, (call) async {
      if (call.method == 'Clipboard.setData') copied.add((call.arguments as Map)['text'] as String);
      return null;
    });
    addTearDown(() => tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(SystemChannels.platform, null));
    final adapter = FakeAdapter({
      'POST /applications/a1/documents/cv/download-link': (_) => (200, {'url': '/api/v1/application-documents/download?token=t',
            'expires_in': 300, 'revision': 1}),
    });
    await tester.pumpWidget(wrap(const Scaffold(body: SingleChildScrollView(child: ExportPanel(appId: 'a1',
        coverLetter: 'Dear team,', resume: '# Ada\n**Engineer**', dirty: false,
        answers: [(question: 'Why us?', answer: 'Because.')]))), fakeOverrides(adapter)));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Download CV (PDF)'));
    await tester.pumpAndSettle();
    expect(adapter.calls.any((c) => c.method == 'POST' && c.path == '/applications/a1/documents/cv/download-link'), isTrue);
    await tester.tap(find.text('Copy cover letter'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Copy CV text'));
    await tester.pumpAndSettle();
    await tester.tap(find.byTooltip('Copy answer: Why us?'));
    await tester.pumpAndSettle();
    expect(copied, ['Dear team,', 'Ada\nEngineer', 'Because.']);
  });

  testWidgets('document preview renders headings, bullets and bold text', (tester) async {
    await tester.pumpWidget(const MaterialApp(home: Scaffold(body: DocumentPreview(
        text: '# Ada Tester\n## Core Skills\n**Aligned with this role:** React\n- Built APIs'))));
    expect(find.text('Ada Tester'), findsOneWidget);
    expect(find.text('CORE SKILLS'), findsOneWidget);
    expect(find.textContaining('Built APIs', findRichText: true), findsOneWidget);
  });
}

Map<String, dynamic> importJson(String status, {String? error}) => {
      'id': 'i-$status', 'provider': 'claude', 'source_filename': 'claude.json', 'import_status': status, 'progress_percent': 100,
      'conversation_count': 0, 'message_count': 0, 'new_message_count': 0, 'duplicate_count': 0, 'excluded_count': 0,
      'rejected_count': 0, 'failed_count': 0, 'validation_report': {}, 'error_message': error, 'created_at': '2026-11-12T14:00:00Z',
      'completed_at': null,
    };

Map<String, dynamic> profileJson({bool generated = false}) => {
      'summary': generated ? 'Evidence suggests hands-on work with Python.' : '', 'version': generated ? 2 : 1, 'user': {},
      'versions': [],
      'pillars': generated
          ? [{'id': 'p1', 'name': 'Python', 'description': 'Python tips', 'category': 'skill', 'rank': 1, 'status': 'proposed', 'subjects': ['Python']}]
          : [],
      'claims': generated
          ? [{'id': 'c1', 'category': 'skill', 'claim_text': 'Builds APIs with FastAPI', 'claim_type': 'demonstrated_skill', 'confidence': 0.8,
              'evidence_references': [], 'is_active': true, 'profile_version': 2, 'subject': 'FastAPI', 'user_feedback': null,
              'verification_status': 'evidence_backed'}]
          : [],
    };

void onboardingTests() {
  testWidgets('password fields can be shown and hidden', (tester) async {
    await tester.pumpWidget(wrap(const LoginScreen(), fakeOverrides(FakeAdapter({}))));
    EditableText field() => tester.widget<EditableText>(find.descendant(of: find.byKey(const Key('password')), matching: find.byType(EditableText)));
    expect(field().obscureText, isTrue);
    await tester.tap(find.byTooltip('Show password'));
    await tester.pump();
    expect(field().obscureText, isFalse);
    await tester.tap(find.byTooltip('Hide password'));
    await tester.pump();
    expect(field().obscureText, isTrue);
  });

  testWidgets('onboarding keeps Continue off until an import succeeds and explains failures', (tester) async {
    await tall(tester);
    final adapter = FakeAdapter({
      'GET /imports': (_) => (200, [importJson('failed', error: "This is Claude's export index (manifest), not your conversations.")]),
      'GET /profile': (_) => (200, profileJson()),
    });
    await tester.pumpWidget(wrap(const OnboardingScreen(), fakeOverrides(adapter)));
    await tester.pumpAndSettle();
    expect(find.textContaining('export index'), findsOneWidget);
    expect(find.textContaining('None of your uploads were imported yet'), findsOneWidget);
    expect(tester.widget<FilledButton>(find.widgetWithText(FilledButton, 'Continue')).onPressed, isNull);
  });

  testWidgets('a failed import can be deleted after confirmation', (tester) async {
    await tall(tester);
    var deleted = false;
    final adapter = FakeAdapter({
      'GET /imports': (_) => (200, deleted ? [] : [importJson('failed', error: 'Unrecognised export format')]),
      'GET /profile': (_) => (200, profileJson()),
      'DELETE /imports/i-failed': (_) {
        deleted = true;
        return (200, {'conversations': 0, 'messages': 0});
      },
    });
    await tester.pumpWidget(wrap(const OnboardingScreen(), fakeOverrides(adapter)));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('delete-import-i-failed')));
    await tester.pumpAndSettle();
    expect(find.textContaining("didn't add any conversations"), findsOneWidget);
    await tester.tap(find.text('Delete import'));
    await tester.pumpAndSettle();
    final del = adapter.calls.firstWhere((c) => c.method == 'DELETE');
    expect(del.queryParameters, {'confirm': true});
    expect(find.text('claude.json'), findsNothing);
  });

  testWidgets('generating the profile shows it before moving on to claims', (tester) async {
    await tall(tester);
    var generated = false;
    final adapter = FakeAdapter({
      'GET /imports': (_) => (200, [importJson('completed')]),
      'GET /profile': (_) => (200, profileJson(generated: generated)),
      'POST /profile/analyze': (_) {
        generated = true;
        return (200, profileJson(generated: true));
      },
    });
    await tester.pumpWidget(wrap(const OnboardingScreen(), fakeOverrides(adapter)));
    await tester.pumpAndSettle();
    await tester.tap(find.text('3. Generate profile'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Generate profile'));
    await tester.pumpAndSettle();
    expect(find.textContaining('Evidence suggests hands-on work with Python.'), findsOneWidget);
    expect(find.textContaining('1 claims · 1 proposed content pillars'), findsOneWidget);
    await tester.tap(find.text('Review claims'));
    await tester.pumpAndSettle();
    expect(find.text('Builds APIs with FastAPI'), findsOneWidget);
  });
}

Map<String, dynamic> userJson() => {
      'id': 'u1', 'email': 'ada@example.com', 'display_name': 'Ada', 'timezone': 'Africa/Lagos', 'created_at': '2026-11-01T00:00:00Z',
      'default_length': 'medium', 'preferred_tone': 'thoughtful', 'reading_level': 'professional', 'professional_description': null,
      'target_audience': null, 'posting_frequency_per_week': 3, 'publishing_windows': [], 'excluded_days': [],
      'excluded_categories': [], 'excluded_keywords': [], 'research_exclusions': [], 'integration_settings': {},
      'notification_preferences': {}, 'onboarding_state': {'completed': true}, 'publishing_preferences': {}, 'is_admin': true, 'email_verified': true,
      'theme_preference': 'system', 'topic_score_weights': null,
    };
