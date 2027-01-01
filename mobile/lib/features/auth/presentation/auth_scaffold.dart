import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:go_router/go_router.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/motion.dart';

/// Shared look for sign-in, sign-up and password screens, laid out like a native app: a round back button,
/// the brand mark (it flies in from the welcome screen), a large title and the form directly on the page.
class AuthScaffold extends StatelessWidget {
  const AuthScaffold({super.key, required this.title, required this.subtitle, required this.child});
  final String title;
  final String subtitle;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final canPop = GoRouter.maybeOf(context)?.canPop() ?? Navigator.of(context).canPop();
    final t = Theme.of(context).textTheme;
    return AnnotatedRegion<SystemUiOverlayStyle>(
      value: systemBarsFor(Theme.of(context).brightness),
      child: Scaffold(
        backgroundColor: c.bg,
        body: Stack(children: [
          // A soft brand glow in the corner keeps the page warm without a web-style banner.
          Positioned(
            right: -120,
            top: -140,
            child: IgnorePointer(
              child: Container(
                width: 340,
                height: 340,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  gradient: RadialGradient(colors: [c.primarySoft, c.bg.withValues(alpha: 0)]),
                ),
              ),
            ),
          ),
          SafeArea(
            child: SingleChildScrollView(
              keyboardDismissBehavior: ScrollViewKeyboardDismissBehavior.onDrag,
              padding: const EdgeInsets.fromLTRB(AppSpacing.s5, AppSpacing.s2, AppSpacing.s5, 0),
              child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                SizedBox(
                  height: 48,
                  child: Align(
                    alignment: Alignment.centerLeft,
                    child: canPop
                        ? IconButton.filledTonal(
                            tooltip: 'Back',
                            style: IconButton.styleFrom(backgroundColor: c.surface, foregroundColor: c.text),
                            icon: const Icon(Icons.arrow_back_rounded),
                            onPressed: () => Navigator.of(context).maybePop(),
                          )
                        : null,
                  ),
                ),
                const SizedBox(height: AppSpacing.s4),
                const Align(
                  alignment: Alignment.centerLeft,
                  child: Hero(tag: 'brand-mark', child: BrandMark(size: 56)),
                ),
                const SizedBox(height: AppSpacing.s5),
                FadeSlideIn(child: Text(title, style: t.headlineMedium)),
                const SizedBox(height: AppSpacing.s2),
                FadeSlideIn(index: 1, child: Text(subtitle, style: t.bodyLarge?.copyWith(color: c.textMuted))),
                const SizedBox(height: AppSpacing.s6),
                FadeSlideIn(index: 2, offset: 28, child: child),
                const SizedBox(height: AppSpacing.s6),
              ]),
            ),
          ),
        ]),
      ),
    );
  }
}
