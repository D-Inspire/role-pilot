import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../features/applications/presentation/application_review_screen.dart';
import '../../features/applications/presentation/applications_screen.dart';
import '../../features/auth/presentation/login_screen.dart';
import '../../features/auth/presentation/password_screens.dart';
import '../../features/auth/presentation/register_screen.dart';
import '../../features/home/presentation/home_screen.dart';
import '../../features/jobs/presentation/job_detail_screen.dart';
import '../../features/jobs/presentation/job_settings_screens.dart';
import '../../features/jobs/presentation/jobs_screen.dart';
import '../../features/knowledge/presentation/knowledge_screen.dart';
import '../../features/more/presentation/more_screens.dart';
import '../../features/review/presentation/draft_detail_screen.dart';
import '../../features/review/presentation/review_screen.dart';
import '../../features/services/presentation/services_screen.dart';
import '../../features/studio/presentation/studio_screen.dart';
import '../../features/topics/presentation/topics_screen.dart';
import '../providers.dart';
import '../theme/app_theme.dart';
import '../theme/app_tokens.dart';

final rootNavigatorKey = GlobalKey<NavigatorState>();
/// Reachable while signed out (account creation and the password-reset flow).
const _publicPaths = {'/register', '/forgot-password', '/reset-password'};

/// Routes double as deep links (`rolepilot://app/jobs/<id>`, notification taps).
final routerProvider = Provider<GoRouter>((ref) {
  final refresh = ValueNotifier(0);
  ref.listen(authProvider, (_, _) => refresh.value++);
  return GoRouter(
    navigatorKey: rootNavigatorKey,
    initialLocation: '/home',
    refreshListenable: refresh,
    redirect: (context, state) {
      final auth = ref.read(authProvider);
      if (auth == AuthStatus.unknown) return null;
      final atLogin = state.matchedLocation == '/login';
      // Sign-up and password reset work signed out (reset also from an emailed deep link while signed in).
      if (_publicPaths.contains(state.matchedLocation)) return null;
      if (auth == AuthStatus.signedOut) return atLogin ? null : '/login';
      if (atLogin) return '/home';
      return null;
    },
    routes: [
      GoRoute(path: '/login', builder: (_, _) => const LoginScreen()),
      GoRoute(path: '/register', builder: (_, _) => const RegisterScreen()),
      GoRoute(path: '/forgot-password', builder: (_, _) => const ForgotPasswordScreen()),
      GoRoute(path: '/reset-password', builder: (_, s) => ResetPasswordScreen(token: s.uri.queryParameters['token'])),
      GoRoute(path: '/change-password', builder: (_, _) => const ChangePasswordScreen()),
      StatefulShellRoute(
        builder: (context, state, shell) => _Shell(shell: shell),
        // Every tab stays alive (scroll position, form state); switching cross-fades between them.
        navigatorContainerBuilder: (context, shell, children) => _FadingBranches(index: shell.currentIndex, children: children),
        branches: [
          StatefulShellBranch(routes: [GoRoute(path: '/home', builder: (_, _) => const HomeScreen())]),
          StatefulShellBranch(routes: [GoRoute(path: '/review', builder: (_, _) => const ReviewScreen())]),
          StatefulShellBranch(routes: [GoRoute(path: '/topics', builder: (_, _) => const TopicsScreen())]),
          StatefulShellBranch(routes: [GoRoute(path: '/jobs', builder: (_, _) => const JobsScreen())]),
          StatefulShellBranch(routes: [GoRoute(path: '/more', builder: (_, _) => const MoreScreen())]),
        ],
      ),
      GoRoute(path: '/drafts/:id', builder: (_, s) => DraftDetailScreen(id: s.pathParameters['id']!)),
      GoRoute(path: '/jobs/:id', builder: (_, s) => JobDetailScreen(id: s.pathParameters['id']!)),
      GoRoute(path: '/applications/:id', builder: (_, s) => ApplicationReviewScreen(id: s.pathParameters['id']!)),
      GoRoute(path: '/notifications', builder: (_, _) => const NotificationsScreen()),
      GoRoute(path: '/published', builder: (_, _) => const PublishedScreen()),
      GoRoute(path: '/calendar', builder: (_, _) => const CalendarScreen()),
      GoRoute(
          path: '/accounts',
          builder: (_, s) => AccountsScreen(connected: s.uri.queryParameters['connected'], error: s.uri.queryParameters['error'])),
      GoRoute(path: '/onboarding', builder: (_, _) => const OnboardingScreen()),
      GoRoute(path: '/knowledge', builder: (_, _) => const KnowledgeScreen()),
      GoRoute(path: '/studio', builder: (_, _) => const StudioScreen()),
      GoRoute(path: '/applications', builder: (_, _) => const ApplicationsScreen()),
      GoRoute(path: '/jobs-preferences', builder: (_, _) => const JobPreferencesScreen()),
      GoRoute(path: '/jobs-sources', builder: (_, _) => const JobSourcesScreen()),
      GoRoute(path: '/analytics', builder: (_, _) => const AnalyticsScreen()),
      GoRoute(path: '/settings', builder: (_, _) => const SettingsScreen()),
      GoRoute(path: '/services', builder: (_, _) => const ServicesScreen()),
    ],
  );
});

class _FadingBranches extends StatelessWidget {
  const _FadingBranches({required this.index, required this.children});
  final int index;
  final List<Widget> children;
  @override
  Widget build(BuildContext context) {
    final animate = !(MediaQuery.maybeDisableAnimationsOf(context) ?? false);
    return Stack(fit: StackFit.expand, children: [
      for (final (i, child) in children.indexed)
        IgnorePointer(
          ignoring: i != index,
          child: TickerMode(
            enabled: i == index,
            child: AnimatedOpacity(
              opacity: i == index ? 1 : 0,
              duration: animate ? const Duration(milliseconds: 260) : Duration.zero,
              curve: Curves.easeOutCubic,
              child: AnimatedSlide(
                offset: i == index ? Offset.zero : const Offset(0, 0.015),
                duration: animate ? const Duration(milliseconds: 260) : Duration.zero,
                curve: Curves.easeOutCubic,
                child: ExcludeSemantics(excluding: i != index, child: child),
              ),
            ),
          ),
        ),
    ]);
  }
}

class _Shell extends StatelessWidget {
  const _Shell({required this.shell});
  final StatefulNavigationShell shell;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Scaffold(
      extendBody: false,
      body: shell,
      bottomNavigationBar: DecoratedBox(
        decoration: BoxDecoration(
          color: c.surface,
          borderRadius: const BorderRadius.vertical(top: Radius.circular(AppRadius.lg)),
          boxShadow: [BoxShadow(color: c.text.withValues(alpha: 0.07), blurRadius: 24, offset: const Offset(0, -6))],
        ),
        child: ClipRRect(
          borderRadius: const BorderRadius.vertical(top: Radius.circular(AppRadius.lg)),
          child: NavigationBar(
            selectedIndex: shell.currentIndex,
            animationDuration: const Duration(milliseconds: 420),
            onDestinationSelected: (i) => shell.goBranch(i, initialLocation: i == shell.currentIndex),
            destinations: const [
              NavigationDestination(icon: Icon(Icons.home_outlined), selectedIcon: Icon(Icons.home_rounded), label: 'Home'),
              NavigationDestination(
                  icon: Icon(Icons.task_alt_outlined), selectedIcon: Icon(Icons.task_alt_rounded), label: 'Review'),
              NavigationDestination(
                  icon: Icon(Icons.auto_awesome_outlined), selectedIcon: Icon(Icons.auto_awesome), label: 'Topics'),
              NavigationDestination(
                  icon: Icon(Icons.work_outline_rounded), selectedIcon: Icon(Icons.work_rounded), label: 'Jobs'),
              NavigationDestination(icon: Icon(Icons.grid_view_outlined), selectedIcon: Icon(Icons.grid_view_rounded), label: 'More'),
            ],
          ),
        ),
      ),
    );
  }
}
