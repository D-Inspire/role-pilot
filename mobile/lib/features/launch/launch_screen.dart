import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/providers.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/app_tokens.dart';
import '../../core/ui/motion.dart';

/// The opening screen. It starts exactly where the native splash leaves off (same background, logo in the middle),
/// then the mark springs up, the wordmark and tagline rise in, and the app moves on once sign-in state is known.
class LaunchScreen extends ConsumerStatefulWidget {
  const LaunchScreen({super.key});
  @override
  ConsumerState<LaunchScreen> createState() => _LaunchScreenState();
}

class _LaunchScreenState extends ConsumerState<LaunchScreen> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(vsync: this, duration: const Duration(milliseconds: 1500));

  Animation<double> _interval(double from, double to, [Curve curve = Curves.easeOutCubic]) =>
      CurvedAnimation(parent: _c, curve: Interval(from, to, curve: curve));
  late final _mark = _interval(0, 0.45, Curves.easeOutBack);
  late final _lift = _interval(0.3, 0.6);
  late final _word = _interval(0.4, 0.75);
  late final _tag = _interval(0.55, 0.9);
  late final _dots = _interval(0.7, 1);

  @override
  void initState() {
    super.initState();
    _c.addStatusListener((s) {
      if (s == AnimationStatus.completed && mounted) ref.read(launchDoneProvider.notifier).state = true;
    });
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      if (MediaQuery.maybeDisableAnimationsOf(context) ?? false) {
        _c.value = 1;
        ref.read(launchDoneProvider.notifier).state = true;
      } else {
        _c.forward();
      }
    });
  }

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return AnnotatedRegion<SystemUiOverlayStyle>(
      value: systemBarsFor(Theme.of(context).brightness),
      child: Scaffold(
        backgroundColor: c.bg,
        body: AnimatedBuilder(
          animation: _c,
          builder: (context, _) => Stack(children: [
            // A soft brand glow blooms behind the mark.
            Center(
              child: Opacity(
                opacity: (_mark.value * 0.9).clamp(0, 1),
                child: Container(
                  width: 280 * (0.6 + 0.4 * _mark.value),
                  height: 280 * (0.6 + 0.4 * _mark.value),
                  decoration: BoxDecoration(
                    shape: BoxShape.circle,
                    gradient: RadialGradient(colors: [c.primarySoft, c.bg.withValues(alpha: 0)]),
                  ),
                ),
              ),
            ),
            Center(
              child: Transform.translate(
                offset: Offset(0, -36 * _lift.value),
                child: Column(mainAxisSize: MainAxisSize.min, children: [
                  Transform.scale(
                    scale: 0.6 + 0.4 * _mark.value,
                    child: Opacity(
                      opacity: _mark.value.clamp(0, 1),
                      child: Container(
                        decoration: BoxDecoration(
                          borderRadius: BorderRadius.circular(26),
                          boxShadow: [BoxShadow(color: AppBrand.end.withValues(alpha: 0.28 * _mark.value), blurRadius: 30,
                              offset: const Offset(0, 12))],
                        ),
                        child: const Hero(tag: 'brand-mark', child: BrandMark(size: 104)),
                      ),
                    ),
                  ),
                  SizedBox(height: AppSpacing.s5 * _lift.value),
                  Opacity(
                    opacity: _word.value,
                    child: Transform.translate(
                      offset: Offset(0, 14 * (1 - _word.value)),
                      child: const _Wordmark(),
                    ),
                  ),
                  const SizedBox(height: AppSpacing.s2),
                  Opacity(
                    opacity: _tag.value,
                    child: Transform.translate(
                      offset: Offset(0, 10 * (1 - _tag.value)),
                      child: Text('Your content & career co-pilot',
                          style: Theme.of(context).textTheme.bodyMedium?.copyWith(color: c.textMuted)),
                    ),
                  ),
                ]),
              ),
            ),
            Positioned(
              left: 0,
              right: 0,
              bottom: MediaQuery.paddingOf(context).bottom + AppSpacing.s7,
              child: Opacity(opacity: _dots.value, child: _LoadingDots(progress: _c.value)),
            ),
          ]),
        ),
      ),
    );
  }
}

class _Wordmark extends StatelessWidget {
  const _Wordmark();
  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    const base = TextStyle(fontFamily: appFontFamily, fontSize: 34, fontWeight: FontWeight.w700, letterSpacing: -0.8);
    return Text.rich(
      TextSpan(children: [
        TextSpan(text: 'Role', style: base.copyWith(color: c.text)),
        TextSpan(text: 'Pilot', style: base.copyWith(color: c.primary)),
      ]),
      semanticsLabel: 'RolePilot',
    );
  }
}

/// Three dots that swell one after another.
class _LoadingDots extends StatelessWidget {
  const _LoadingDots({required this.progress});
  final double progress;
  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return ExcludeSemantics(
      child: Row(mainAxisAlignment: MainAxisAlignment.center, children: [
        for (var i = 0; i < 3; i++)
          Builder(builder: (_) {
            final t = ((progress * 3 - i * 0.35) % 1).clamp(0.0, 1.0);
            final s = 1 - (t - 0.5).abs() * 2;
            return Container(
              margin: const EdgeInsets.symmetric(horizontal: 4),
              width: 8 + 4 * s,
              height: 8 + 4 * s,
              decoration: BoxDecoration(shape: BoxShape.circle, color: c.primary.withValues(alpha: 0.35 + 0.65 * s)),
            );
          }),
      ]),
    );
  }
}
