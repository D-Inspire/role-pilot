import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../features/applications/presentation/application_review_screen.dart';
import '../../features/applications/presentation/applications_screen.dart';
import '../../features/applications/presentation/sent_messages_screen.dart';
import '../../features/auth/presentation/login_screen.dart';
import '../../features/auth/presentation/password_screens.dart';
import '../../features/auth/presentation/register_screen.dart';
import '../../features/auth/presentation/verify_email_screen.dart';
import '../../features/home/presentation/home_screen.dart';
import '../../features/jobs/presentation/job_detail_screen.dart';
import '../../features/jobs/presentation/job_settings_screens.dart';
import '../../features/jobs/presentation/jobs_screen.dart';
import '../../features/jobs/presentation/link_import_screen.dart';
import '../../features/knowledge/presentation/knowledge_screen.dart';
import '../../features/more/presentation/cv_design_screen.dart';
import '../../features/more/presentation/mailboxes_screen.dart';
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
/// Reachable while signed out (account creation, email verification and the password-reset flow).
const _publicPaths = {'/register', '/verify-email', '/forgot-password', '/reset-password'};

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
      GoRoute(path: '/verify-email', builder: (_, s) => VerifyEmailScreen(
          email: s.uri.queryParameters['email'] ?? '', devCode: s.uri.queryParameters['dev'])),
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
      // Not under /applications/ — that would be read as an application id.
      GoRoute(path: '/applications-sent', builder: (_, s) => SentMessagesScreen(applicationId: s.uri.queryParameters['application'])),
      GoRoute(path: '/jobs-preferences', builder: (_, _) => const JobPreferencesScreen()),
      GoRoute(path: '/jobs-sources', builder: (_, _) => const JobSourcesScreen()),
      // Mailbox OAuth returns here: rolepilot://app/mailboxes?connected=gmail&email=… or ?error=…
      GoRoute(
          path: '/mailboxes',
          builder: (_, s) => MailboxesScreen(
              connected: s.uri.queryParameters['connected'],
              email: s.uri.queryParameters['email'],
              error: s.uri.queryParameters['error'],
              message: s.uri.queryParameters['message'])),
      // Not under /jobs/ — that would be read as a job id. Opened by the Android share sheet too (LINK-009).
      GoRoute(
          path: '/jobs-import',
          builder: (_, s) => LinkImportScreen(initialUrl: s.uri.queryParameters['url'], initialText: s.uri.queryParameters['text'])),
      GoRoute(path: '/analytics', builder: (_, _) => const AnalyticsScreen()),
      GoRoute(path: '/settings', builder: (_, _) => const SettingsScreen()),
      GoRoute(path: '/applicant', builder: (_, _) => const ApplicantScreen()),
      GoRoute(path: '/cv-design', builder: (_, _) => const CvDesignScreen()),
      GoRoute(path: '/services', builder: (_, _) => const ServicesScreen()),
    ],
  );
});

/// Keeps every tab alive (scroll position, form state). Inactive tabs are offstage — not painted, not hit-testable,
/// hidden from screen readers — and the newly selected tab fades and lifts in.
class _FadingBranches extends StatelessWidget {
  const _FadingBranches({required this.index, required this.children});
  final int index;
  final List<Widget> children;
  @override
  Widget build(BuildContext context) {
    final animate = !(MediaQuery.maybeDisableAnimationsOf(context) ?? false);
    return Stack(fit: StackFit.expand, children: [
      for (final (i, child) in children.indexed)
        if (i != index)
          Offstage(child: TickerMode(enabled: false, child: child))
        else
          TweenAnimationBuilder<double>(
            key: ValueKey(i),
            tween: Tween(begin: animate ? 0 : 1, end: 1),
            duration: const Duration(milliseconds: 280),
            curve: Curves.easeOutCubic,
            builder: (_, t, c) => Opacity(opacity: t, child: Transform.translate(offset: Offset(0, 10 * (1 - t)), child: c)),
            child: child,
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
      // Android back on Review / Topics / Jobs / More returns to Home instead of closing the app.
      body: PopScope(
        canPop: shell.currentIndex == 0,
        onPopInvokedWithResult: (didPop, _) {
          if (!didPop) shell.goBranch(0);
        },
        child: shell,
      ),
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
