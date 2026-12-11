// Back navigation: every screen has a back arrow, and Android back on a tab returns to Home.
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rolepilot_mobile/app.dart';
import 'package:rolepilot_mobile/core/routing/router.dart';

import 'helpers/fake_api.dart';

Future<ProviderContainer> launch(WidgetTester tester) async {
  await tester.binding.setSurfaceSize(const Size(420, 2600));
  addTearDown(() => tester.binding.setSurfaceSize(null));
  final adapter = FakeAdapter({
    'GET /dashboard': (_) => (200, dashboardJson()),
    'GET /publishing/policy': (_) => (200, policyJson()),
    'GET /approvals/queue': (_) => (200, {'drafts': [], 'applications': []}),
    'GET /notifications': (_) => (200, []),
  });
  final container = ProviderContainer(overrides: fakeOverrides(adapter));
  addTearDown(container.dispose);
  await tester.pumpWidget(UncontrolledProviderScope(container: container, child: const RolePilotApp(enablePush: false)));
  await tester.pumpAndSettle();
  return container;
}

String location(ProviderContainer c) => c.read(routerProvider).routerDelegate.currentConfiguration.uri.path;

void main() {
  testWidgets('tab screens have a back arrow that returns to Home; Home has none', (tester) async {
    final c = await launch(tester);
    expect(location(c), '/home');
    expect(find.byTooltip('Back to Home'), findsNothing);

    await tester.tap(find.text('Review').last);
    await tester.pumpAndSettle();
    expect(location(c), '/review');
    await tester.tap(find.byTooltip('Back to Home'));
    await tester.pumpAndSettle();
    expect(location(c), '/home');
  });

  testWidgets('pages opened from another screen go back to it', (tester) async {
    final c = await launch(tester);
    c.read(routerProvider).go('/more');
    await tester.pumpAndSettle();
    await tester.tap(find.text('Notifications'));
    await tester.pumpAndSettle();
    expect(find.widgetWithText(AppBar, 'Notifications'), findsOneWidget);
    // Opened on top of More, so it gets the standard back button (not "Back to Home").
    expect(find.byTooltip('Back to Home'), findsNothing);
    await tester.tap(find.byType(BackButton));
    await tester.pumpAndSettle();
    expect(find.widgetWithText(AppBar, 'Notifications'), findsNothing);
    expect(find.widgetWithText(AppBar, 'More'), findsOneWidget);
  });

  testWidgets('Android back on a tab returns to Home instead of closing the app', (tester) async {
    final c = await launch(tester);
    c.read(routerProvider).go('/review');
    await tester.pumpAndSettle();
    await tester.binding.handlePopRoute();
    await tester.pumpAndSettle();
    expect(location(c), '/home');
  });
}
