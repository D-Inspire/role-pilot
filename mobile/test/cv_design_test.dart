// CV designer (web parity: /settings/cv-design, PRD v1.2 Phases 5–6).
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rolepilot_mobile/features/more/presentation/cv_design_screen.dart';

import 'helpers/fake_api.dart';

const _emerald = {'heading': '#1F2937', 'accent': '#13805B', 'text': '#1F2937', 'muted': '#5A6370'};
const _style = {'template': 'classic', 'palette': 'emerald', 'colors': _emerald, 'font': 'poppins',
  'section_order': ['summary', 'skills', 'experience'], 'hidden_sections': <String>[]};

Map<String, dynamic> catalogJson() => {
      'templates': [
        {'key': 'classic', 'label': 'Classic', 'description': 'One column', 'ats_friendly': true},
        {'key': 'modern', 'label': 'Modern', 'description': 'Sidebar', 'ats_friendly': false},
      ],
      'palettes': [
        {'key': 'emerald', 'label': 'Emerald', 'colors': _emerald},
        {'key': 'navy', 'label': 'Navy', 'colors': {'heading': '#14213D', 'accent': '#1D4E89', 'text': '#1F2937', 'muted': '#55606E'}},
      ],
      'fonts': [{'key': 'poppins', 'label': 'Poppins', 'kind': 'sans'}, {'key': 'ptserif', 'label': 'PT Serif', 'kind': 'serif'}],
      'sections': [{'key': 'summary', 'label': 'Professional summary'}, {'key': 'skills', 'label': 'Skills'},
        {'key': 'experience', 'label': 'Experience'}],
      'default_style': _style,
      'min_contrast': {'text': 4.5, 'muted': 4.5, 'heading': 3.0, 'accent': 3.0},
    };

Future<void> tall(WidgetTester tester) async {
  await tester.binding.setSurfaceSize(const Size(420, 3400));
  addTearDown(() => tester.binding.setSurfaceSize(null));
}

void main() {
  test('contrast helper matches WCAG', () {
    expect(contrastOnWhite('#000000'), 21);
    expect(contrastOnWhite('#FFFFFF'), 1);
    expect(contrastOnWhite('nope'), 0);
  });

  testWidgets('saves template, palette and hidden sections', (tester) async {
    await tall(tester);
    final adapter = FakeAdapter({
      'GET /cv-styles/catalog': (_) => (200, catalogJson()),
      'GET /me/cv-style': (_) => (200, {'style': _style, 'is_default': true}),
      'PUT /me/cv-style': (req) => (200, {'style': req.data, 'is_default': false}),
    });
    await tester.pumpWidget(wrap(const CvDesignScreen(), fakeOverrides(adapter)));
    await tester.pumpAndSettle();
    expect(tester.widget<FilledButton>(find.byKey(const Key('cv-save'))).onPressed, isNull);
    expect(find.text('Less ATS-friendly'), findsOneWidget);
    await tester.tap(find.byKey(const Key('template-modern')));
    await tester.tap(find.byKey(const Key('palette-navy')));
    await tester.pump();
    await tester.tap(find.byKey(const Key('section-skills')));
    await tester.pump();
    await tester.tap(find.byKey(const Key('cv-save')));
    await tester.pumpAndSettle();
    final body = adapter.calls.firstWhere((c) => c.method == 'PUT').data as Map<String, dynamic>;
    expect(body['template'], 'modern');
    expect(body['palette'], 'navy');
    expect((body['colors'] as Map)['accent'], '#1D4E89');
    expect(body['hidden_sections'], ['skills']);
  });

  testWidgets('an unreadable colour shows the server suggestion', (tester) async {
    await tall(tester);
    final adapter = FakeAdapter({
      'GET /cv-styles/catalog': (_) => (200, catalogJson()),
      'GET /me/cv-style': (_) => (200, {'style': _style, 'is_default': true}),
      'PUT /me/cv-style': (_) => (422, {'error': {'code': 'low_contrast', 'message': 'Some colours are too light to read on white (body text).',
            'details': {'problems': [{'field': 'text', 'label': 'Body text', 'ratio': 1.4, 'required': 4.5, 'suggestion': '#6B6B6B'}]}}}),
    });
    await tester.pumpWidget(wrap(const CvDesignScreen(), fakeOverrides(adapter)));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const Key('color-text')), '#DDDDDD');
    await tester.pump();
    expect(find.textContaining('needs 4.5:1'), findsOneWidget);
    await tester.tap(find.byKey(const Key('cv-save')));
    await tester.pumpAndSettle();
    expect(find.textContaining('too light to read'), findsOneWidget);
    await tester.tap(find.text('Use #6B6B6B instead'));
    await tester.pump();
    expect(tester.widget<TextField>(find.byKey(const Key('color-text'))).controller!.text, '#6B6B6B');
  });
}
