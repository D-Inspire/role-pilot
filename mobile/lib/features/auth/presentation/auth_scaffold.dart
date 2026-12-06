import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/motion.dart';

/// Shared look for sign-in, sign-up and password screens: a warm gradient hero with the brand, and the form on a
/// rounded sheet that glides up over it.
class AuthScaffold extends StatelessWidget {
  const AuthScaffold({super.key, required this.title, required this.subtitle, required this.child});
  final String title;
  final String subtitle;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final canPop = GoRouter.maybeOf(context)?.canPop() ?? Navigator.of(context).canPop();
    return Scaffold(
      backgroundColor: c.bg,
      body: Stack(
        children: [
          const Positioned(left: 0, right: 0, top: 0, height: 340, child: _HeroBackground()),
          SafeArea(
            child: SingleChildScrollView(
              padding: const EdgeInsets.fromLTRB(AppSpacing.s4, AppSpacing.s3, AppSpacing.s4, AppSpacing.s6),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Row(
                    children: [
                      if (canPop)
                        IconButton(
                          tooltip: 'Back',
                          style: IconButton.styleFrom(foregroundColor: AppBrand.on),
                          icon: const Icon(Icons.arrow_back_rounded),
                          onPressed: () => Navigator.of(context).maybePop(),
                        ),
                    ],
                  ),
                  const SizedBox(height: AppSpacing.s3),
                  const FadeSlideIn(child: Center(child: BrandLockup(size: 46, onBrand: true))),
                  const SizedBox(height: AppSpacing.s3),
                  FadeSlideIn(
                    index: 1,
                    child: Text(
                      'Your voice and job search, always under your control.',
                      textAlign: TextAlign.center,
                      style: TextStyle(color: AppBrand.on.withValues(alpha: 0.94)),
                    ),
                  ),
                  const SizedBox(height: AppSpacing.s6),
                  FadeSlideIn(
                    index: 2,
                    offset: 40,
                    child: Container(
                      padding: const EdgeInsets.fromLTRB(AppSpacing.s5, AppSpacing.s5 + 4, AppSpacing.s5, AppSpacing.s5),
                      decoration: BoxDecoration(
                        color: c.surface,
                        borderRadius: BorderRadius.circular(32),
                        boxShadow: softShadow(c, strength: 2),
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          Text(title, style: Theme.of(context).textTheme.headlineSmall),
                          const SizedBox(height: AppSpacing.s1 + 2),
                          Text(subtitle, style: Theme.of(context).textTheme.bodySmall),
                          const SizedBox(height: AppSpacing.s5),
                          child,
                        ],
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _HeroBackground extends StatelessWidget {
  const _HeroBackground();
  @override
  Widget build(BuildContext context) => const DecoratedBox(
    decoration: BoxDecoration(
      gradient: brandGradient,
      borderRadius: BorderRadius.vertical(bottom: Radius.circular(44)),
    ),
    child: GradientHero(radius: 0, padding: EdgeInsets.zero, child: SizedBox.expand()),
  );
}
