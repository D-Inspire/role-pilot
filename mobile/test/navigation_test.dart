// Native navigation: tab roots have no back arrow, pushed pages go back to where they came from, Android back on a
// tab returns to Home, and on Home a second back press closes the app.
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
  testWidgets('cold start plays the launch screen, then opens Home when signed in', (tester) async {
    final c = await launch(tester);
    expect(location(c), '/home');
    expect(find.text('Your day at a glance'), findsOneWidget);
  });

  testWidgets('tab roots have no back arrow; Android back on a tab returns to Home', (tester) async {
    final c = await launch(tester);
    expect(find.byTooltip('Back to Home'), findsNothing);
    await tester.tap(find.text('Review').last);
    await tester.pumpAndSettle();
    expect(location(c), '/review');
    expect(find.byTooltip('Back to Home'), findsNothing);
    expect(find.byType(BackButton), findsNothing);
    await tester.binding.handlePopRoute();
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
    expect(location(c), '/more');
  });

  testWidgets('a page reached with no history goes back to Home', (tester) async {
    final c = await launch(tester);
    c.read(routerProvider).go('/notifications');
    await tester.pumpAndSettle();
    await tester.tap(find.byTooltip('Back to Home'));
    await tester.pumpAndSettle();
    expect(location(c), '/home');
  });

  testWidgets('back on Home asks for a second press before closing the app', (tester) async {
    final c = await launch(tester);
    await tester.binding.handlePopRoute();
    await tester.pump();
    expect(find.text('Press back again to exit'), findsOneWidget);
    expect(location(c), '/home');
    await tester.pumpAndSettle(const Duration(seconds: 3));
  });

  testWidgets('the Review tab shows how many decisions are waiting', (tester) async {
    await launch(tester);
    // dashboardJson: 3 drafts awaiting approval + 1 application to review.
    expect(find.bySemanticsLabel('Review, 4 waiting'), findsOneWidget);
  });
}
