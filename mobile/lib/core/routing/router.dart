import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../features/applications/presentation/application_review_screen.dart';
import '../../features/applications/presentation/applications_screen.dart';
import '../../features/applications/presentation/sent_messages_screen.dart';
import '../../features/auth/presentation/login_screen.dart';
import '../../features/auth/presentation/password_screens.dart';
import '../../features/auth/presentation/register_screen.dart';
import '../../features/auth/presentation/verify_email_screen.dart';
import '../../features/auth/presentation/welcome_screen.dart';
import '../../features/home/presentation/home_screen.dart';
import '../../features/jobs/presentation/job_detail_screen.dart';
import '../../features/jobs/presentation/job_settings_screens.dart';
import '../../features/jobs/presentation/jobs_screen.dart';
import '../../features/jobs/presentation/link_import_screen.dart';
import '../../features/knowledge/presentation/knowledge_screen.dart';
import '../../features/launch/launch_screen.dart';
import '../../features/more/presentation/cv_design_screen.dart';
import '../../features/more/presentation/mailboxes_screen.dart';
import '../../features/more/presentation/more_screens.dart';
import '../../features/review/presentation/draft_detail_screen.dart';
import '../../features/review/presentation/review_screen.dart';
import '../../features/services/presentation/services_screen.dart';
import '../../features/studio/presentation/studio_screen.dart';
import '../../features/topics/presentation/topics_screen.dart';
import '../providers.dart';
import '../ui/tab_bar.dart';

final rootNavigatorKey = GlobalKey<NavigatorState>();
/// Reachable while signed out (account creation, email verification and the password-reset flow).
const _publicPaths = {'/register', '/verify-email', '/forgot-password', '/reset-password'};

/// Routes double as deep links (`rolepilot://app/jobs/<id>`, notification taps).
final routerProvider = Provider<GoRouter>((ref) {
  final refresh = ValueNotifier(0);
  ref.listen(authProvider, (_, _) => refresh.value++);
  ref.listen(launchDoneProvider, (_, _) => refresh.value++);
  return GoRouter(
    navigatorKey: rootNavigatorKey,
    // Cold start plays the launch animation; deep links (notifications, shares) open their page directly.
    initialLocation: '/launch',
    refreshListenable: refresh,
    redirect: (context, state) {
      final auth = ref.read(authProvider);
      final loc = state.matchedLocation;
      if (loc == '/launch') {
        if (auth == AuthStatus.unknown || !ref.read(launchDoneProvider)) return null;
        return auth == AuthStatus.signedIn ? '/home' : '/welcome';
      }
      if (auth == AuthStatus.unknown) return null;
      // Sign-up and password reset work signed out (reset also from an emailed deep link while signed in).
      if (_publicPaths.contains(loc)) return null;
      final atEntry = loc == '/login' || loc == '/welcome';
      if (auth == AuthStatus.signedOut) return atEntry ? null : '/welcome';
      if (atEntry) return '/home';
      return null;
    },
    routes: [
      GoRoute(path: '/launch', pageBuilder: (_, s) => _fadePage(s, const LaunchScreen())),
      GoRoute(path: '/welcome', pageBuilder: (_, s) => _fadePage(s, const WelcomeScreen())),
      GoRoute(path: '/login', builder: (_, _) => const LoginScreen()),
      GoRoute(path: '/register', builder: (_, _) => const RegisterScreen()),
      GoRoute(path: '/verify-email', builder: (_, s) => VerifyEmailScreen(
          email: s.uri.queryParameters['email'] ?? '', devCode: s.uri.queryParameters['dev'])),
      GoRoute(path: '/forgot-password', builder: (_, _) => const ForgotPasswordScreen()),
      GoRoute(path: '/reset-password', builder: (_, s) => ResetPasswordScreen(token: s.uri.queryParameters['token'])),
      GoRoute(path: '/change-password', builder: (_, _) => const ChangePasswordScreen()),
      StatefulShellRoute(
        // Arriving from launch, welcome or sign-in fades the app in rather than sliding a page over it.
        pageBuilder: (context, state, shell) => _fadePage(state, _Shell(shell: shell)),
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
      GoRoute(path: '/onboarding', pageBuilder: (_, s) => _sheetPage(s, const OnboardingScreen())),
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
          pageBuilder: (_, s) => _sheetPage(
              s, LinkImportScreen(initialUrl: s.uri.queryParameters['url'], initialText: s.uri.queryParameters['text']))),
      GoRoute(path: '/analytics', builder: (_, _) => const AnalyticsScreen()),
      GoRoute(path: '/settings', builder: (_, _) => const SettingsScreen()),
      GoRoute(path: '/applicant', builder: (_, _) => const ApplicantScreen()),
      GoRoute(path: '/cv-design', builder: (_, _) => const CvDesignScreen()),
      GoRoute(path: '/services', builder: (_, _) => const ServicesScreen()),
    ],
  );
});

/// Cross-fade with a slight zoom, for moving between whole areas of the app (launch → welcome → app).
Page<void> _fadePage(GoRouterState state, Widget child) => CustomTransitionPage<void>(
      key: state.pageKey,
      child: child,
      transitionDuration: const Duration(milliseconds: 520),
      reverseTransitionDuration: const Duration(milliseconds: 300),
      transitionsBuilder: (context, animation, _, child) {
        final t = CurvedAnimation(parent: animation, curve: Curves.easeOutCubic);
        return FadeTransition(
          opacity: t,
          child: ScaleTransition(scale: Tween(begin: 0.96, end: 1.0).animate(t), child: child),
        );
      },
    );

/// Full-screen task (apply from link, set-up): slides up from the bottom and shows a close button.
Page<void> _sheetPage(GoRouterState state, Widget child) =>
    MaterialPage<void>(key: state.pageKey, fullscreenDialog: true, child: child);

/// Keeps every tab alive (scroll position, form state). Inactive tabs are offstage — not painted, not hit-testable,
/// hidden from screen readers — and the newly selected tab fades in quickly, like native tab switching.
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
            duration: const Duration(milliseconds: 200),
            curve: Curves.easeOut,
            builder: (_, t, c) => Opacity(opacity: t, child: c),
            child: child,
          ),
    ]);
  }
}

class _Shell extends ConsumerStatefulWidget {
  const _Shell({required this.shell});
  final StatefulNavigationShell shell;
  @override
  ConsumerState<_Shell> createState() => _ShellState();
}

class _ShellState extends ConsumerState<_Shell> {
  DateTime? _backArmedAt;

  /// Android back: other tabs return to Home; on Home, a second press within two seconds closes the app.
  void _onBack() {
    final shell = widget.shell;
    if (shell.currentIndex != 0) {
      shell.goBranch(0);
      return;
    }
    final now = DateTime.now();
    if (_backArmedAt != null && now.difference(_backArmedAt!) < const Duration(seconds: 2)) {
      SystemNavigator.pop();
      return;
    }
    _backArmedAt = now;
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(const SnackBar(content: Text('Press back again to exit'), duration: Duration(seconds: 2)));
  }

  @override
  Widget build(BuildContext context) {
    final shell = widget.shell;
    // Review carries a badge with everything waiting for a decision.
    final d = ref.watch(dashboardProvider).valueOrNull?.data;
    final waiting = d == null
        ? 0
        : ((d['drafts_awaiting_approval'] as num?) ?? 0).toInt() +
            (((d['jobs'] as Map?)?['applications_awaiting_review'] as num?) ?? 0).toInt();
    return Scaffold(
      body: PopScope(
        canPop: false,
        onPopInvokedWithResult: (didPop, _) {
          if (!didPop) _onBack();
        },
        child: shell,
      ),
      bottomNavigationBar: RpTabBar(
        index: shell.currentIndex,
        onSelect: (i) => shell.goBranch(i, initialLocation: i == shell.currentIndex),
        tabs: [
          const RpTab(Icons.home_outlined, Icons.home_rounded, 'Home'),
          RpTab(Icons.task_alt_outlined, Icons.task_alt_rounded, 'Review', badge: waiting),
          const RpTab(Icons.auto_awesome_outlined, Icons.auto_awesome, 'Topics'),
          const RpTab(Icons.work_outline_rounded, Icons.work_rounded, 'Jobs'),
          const RpTab(Icons.grid_view_outlined, Icons.grid_view_rounded, 'More'),
        ],
      ),
    );
  }
}
