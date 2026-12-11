import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

/// App bar used by every screen except Home and the sign-in flow. Every page gets a back arrow:
/// - pages opened from somewhere else go back to it (Flutter's standard back button);
/// - tab roots (Review, Topics, Jobs, More) and pages reached with a fresh history (e.g. onboarding after
///   sign-up) go back to Home.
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
      final atHome = router == null || router.routerDelegate.currentConfiguration.uri.path == '/home';
      if (!atHome) {
        leading = IconButton(
          tooltip: 'Back to Home',
          icon: const BackButtonIcon(),
          onPressed: () => router.go('/home'),
        );
      }
    }
    return AppBar(title: title, actions: actions, leading: leading);
  }
}
