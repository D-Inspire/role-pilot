import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../network/api_client.dart';
import '../status.dart';
import '../theme/app_theme.dart';
import '../theme/app_tokens.dart';
import 'motion.dart';
import 'widgets.dart';

/// The five tab roots. Like any native app they have no back arrow (Android back returns to Home).
const tabRootPaths = {'/home', '/review', '/topics', '/jobs', '/more'};

/// Compact app bar for pages pushed on top of a tab:
/// - pages opened from somewhere else go back to it (standard back button, or a close button for full-screen flows);
/// - pages reached with a fresh history (e.g. onboarding after sign-up, a notification deep link) go back to Home.
class RpAppBar extends StatelessWidget implements PreferredSizeWidget {
  const RpAppBar({super.key, this.title, this.actions});
  final Widget? title;
  final List<Widget>? actions;

  @override
  Size get preferredSize => const Size.fromHeight(kToolbarHeight);

  @override
  Widget build(BuildContext context) {
    final canPop = ModalRoute.of(context)?.impliesAppBarDismissal ?? false;
    Widget? leading;
    if (!canPop) {
      final router = GoRouter.maybeOf(context);
      final path = router?.routerDelegate.currentConfiguration.uri.path;
      if (router != null && !tabRootPaths.contains(path)) {
        leading = IconButton(
          tooltip: 'Back to Home',
          icon: const BackButtonIcon(),
          onPressed: () => router.go('/home'),
        );
      }
    }
    return AppBar(title: title, actions: actions, leading: leading, automaticallyImplyLeading: canPop);
  }
}

/// A tab screen: a large title that collapses into the bar as you scroll, pull to refresh, and the content below.
class RpTabPage extends StatelessWidget {
  const RpTabPage({super.key, required this.title, required this.children, this.actions, this.onRefresh, this.subtitle,
      this.padding = const EdgeInsets.fromLTRB(AppSpacing.s4, AppSpacing.s1, AppSpacing.s4, AppSpacing.s6)});
  final String title;
  final String? subtitle;
  final List<Widget> children;
  final List<Widget>? actions;
  final Future<void> Function()? onRefresh;
  final EdgeInsets padding;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    Widget scroll = CustomScrollView(
      physics: const AlwaysScrollableScrollPhysics(),
      slivers: [
        SliverAppBar.large(
          automaticallyImplyLeading: false,
          title: Text(title),
          actions: [...?actions, const SizedBox(width: AppSpacing.s2)],
        ),
        if (subtitle != null)
          SliverToBoxAdapter(
            child: Padding(
              padding: const EdgeInsets.fromLTRB(AppSpacing.s4, 0, AppSpacing.s4, AppSpacing.s3),
              child: Text(subtitle!, style: Theme.of(context).textTheme.bodySmall?.copyWith(color: c.textMuted)),
            ),
          ),
        SliverPadding(padding: padding, sliver: SliverList.list(children: children)),
      ],
    );
    if (onRefresh != null) {
      scroll = RefreshIndicator(
        edgeOffset: MediaQuery.paddingOf(context).top + kToolbarHeight,
        onRefresh: () async {
          HapticFeedback.mediumImpact();
          await onRefresh!();
        },
        child: scroll,
      );
    }
    return Scaffold(body: scroll);
  }
}

/// Loading / error / offline states as a list of children for [RpTabPage].
List<Widget> asyncChildren<T>(AsyncValue<T> value, List<Widget> Function(T data) builder,
    {required VoidCallback onRetry, bool Function(T data)? isStale}) {
  return value.when(
    loading: () => const [SkeletonList(padding: EdgeInsets.zero)],
    error: (e, _) => [
      const SizedBox(height: AppSpacing.s6),
      EmptyState(
        icon: Icons.cloud_off_rounded,
        title: 'Couldn’t load this',
        body: e is ApiException ? e.message : 'Check your connection and try again.',
        action: OutlinedButton.icon(onPressed: onRetry, icon: const Icon(Icons.refresh_rounded), label: const Text('Try again')),
      ),
    ],
    data: (d) => [
      if (isStale?.call(d) ?? false) ...[
        const NoticeBox(text: 'Offline — showing saved data. Actions need a connection.', tone: Tone.warning),
        const SizedBox(height: AppSpacing.s3),
      ],
      ...builder(d),
    ],
  );
}

/// Friendly illustrated empty / error state.
class EmptyState extends StatelessWidget {
  const EmptyState({super.key, required this.icon, required this.title, this.body, this.action});
  final IconData icon;
  final String title;
  final String? body;
  final Widget? action;
  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return FadeSlideIn(
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: AppSpacing.s5, horizontal: AppSpacing.s4),
        child: Column(mainAxisSize: MainAxisSize.min, children: [
          Container(
            width: 84,
            height: 84,
            decoration: BoxDecoration(color: c.primarySoft, shape: BoxShape.circle),
            child: Icon(icon, size: 38, color: c.primary),
          ),
          const SizedBox(height: AppSpacing.s4),
          Text(title, textAlign: TextAlign.center, style: Theme.of(context).textTheme.titleMedium),
          if (body != null) ...[
            const SizedBox(height: AppSpacing.s1),
            Text(body!, textAlign: TextAlign.center, style: Theme.of(context).textTheme.bodySmall),
          ],
          if (action != null) ...[const SizedBox(height: AppSpacing.s4), action!],
        ]),
      ),
    );
  }
}
