import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rolepilot_mobile/core/status.dart';
import 'package:rolepilot_mobile/core/theme/app_tokens.dart';
import 'package:rolepilot_mobile/core/ui/widgets.dart';
import 'package:rolepilot_mobile/features/home/presentation/home_screen.dart';

import 'helpers/fake_api.dart';

/// Golden tests for key screens in light and dark (§D.2.4). Goldens are generated on Linux with the
/// Flutter version pinned in .github/workflows/ci.yml (other OSes pass via the tolerance in
/// flutter_test_config.dart). Regenerate on Linux (or in a Linux container) with:
///   flutter test --update-goldens test/golden_test.dart
void main() {
  for (final brightness in Brightness.values) {
    final name = brightness.name;

    testWidgets('status chips — $name', (tester) async {
      await tester.binding.setSurfaceSize(const Size(420, 360));
      await tester.pumpWidget(wrap(
        Scaffold(
          body: Padding(
            padding: const EdgeInsets.all(AppSpacing.s4),
            child: Wrap(spacing: 8, runSpacing: 8, children: [
              for (final s in ['needs_review', 'approved', 'publishing', 'published', 'failed', 'outcome_unknown', 'cancelled',
                'blocked_suspected_fraud'])
                StatusChip(s),
              const RiskChip('low'), const RiskChip('medium'), const RiskChip('high'),
              const ScoreChip(82), const ScoreChip(30), const ScoreChip(90, excluded: true),
              const NoticeBox(text: 'Offline — showing saved data.', tone: Tone.warning),
            ]),
          ),
        ),
        const [],
        brightness: brightness,
      ));
      await expectLater(find.byType(Scaffold), matchesGoldenFile('goldens/status_chips_$name.png'));
    });

    testWidgets('home screen — $name', (tester) async {
      await tester.binding.setSurfaceSize(const Size(420, 900));
      final adapter = FakeAdapter({
        'GET /dashboard': (_) => (200, dashboardJson()),
        'GET /publishing/policy': (_) => (200, policyJson()),
      });
      await tester.pumpWidget(wrap(const HomeScreen(), fakeOverrides(adapter), brightness: brightness));
      await tester.pumpAndSettle();
      await expectLater(find.byType(HomeScreen), matchesGoldenFile('goldens/home_$name.png'));
    });
  }
}
