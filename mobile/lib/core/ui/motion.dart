import 'dart:async';

import 'package:flutter/material.dart';

import '../theme/app_theme.dart';
import '../theme/app_tokens.dart';

bool _reduceMotion(BuildContext context) => MediaQuery.maybeDisableAnimationsOf(context) ?? false;

/// Content glides up and fades in when it first appears. [index] staggers items in a list.
class FadeSlideIn extends StatefulWidget {
  const FadeSlideIn({super.key, required this.child, this.index = 0, this.offset = 18});
  final Widget child;
  final int index;
  final double offset;
  @override
  State<FadeSlideIn> createState() => _FadeSlideInState();
}

class _FadeSlideInState extends State<FadeSlideIn> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(vsync: this, duration: const Duration(milliseconds: 460));
  late final Animation<double> _t = CurvedAnimation(parent: _c, curve: Curves.easeOutCubic);

  Timer? _delay;

  @override
  void initState() {
    super.initState();
    final ms = 45 * widget.index.clamp(0, 10);
    if (ms == 0) {
      _c.forward();
    } else {
      _delay = Timer(Duration(milliseconds: ms), () => _c.forward());
    }
  }

  @override
  void dispose() {
    _delay?.cancel();
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    if (_reduceMotion(context)) return widget.child;
    return AnimatedBuilder(
      animation: _t,
      builder: (_, child) => Opacity(
        opacity: _t.value,
        child: Transform.translate(offset: Offset(0, widget.offset * (1 - _t.value)), child: child),
      ),
      child: widget.child,
    );
  }
}

/// Gives anything tappable a soft press-down scale, like native apps.
class PressableScale extends StatefulWidget {
  const PressableScale({super.key, required this.child, this.onTap});
  final Widget child;
  final VoidCallback? onTap;
  @override
  State<PressableScale> createState() => _PressableScaleState();
}

class _PressableScaleState extends State<PressableScale> {
  bool _down = false;
  @override
  Widget build(BuildContext context) {
    final scale = _down && !_reduceMotion(context) ? 0.97 : 1.0;
    return GestureDetector(
      behavior: HitTestBehavior.opaque,
      onTapDown: widget.onTap == null ? null : (_) => setState(() => _down = true),
      onTapUp: widget.onTap == null ? null : (_) => setState(() => _down = false),
      onTapCancel: () => setState(() => _down = false),
      onTap: widget.onTap,
      child: AnimatedScale(scale: scale, duration: AppMotion.fast, curve: Curves.easeOut, child: widget.child),
    );
  }
}

/// The RolePilot mark (assets/branding/mark.png, rendered from packages/brand/rolepilot-mark.svg).
class BrandMark extends StatelessWidget {
  const BrandMark({super.key, this.size = 40});
  final double size;
  @override
  Widget build(BuildContext context) => ClipRRect(
        borderRadius: BorderRadius.circular(size * 0.23),
        child: Image.asset('assets/branding/mark.png', width: size, height: size, semanticLabel: 'RolePilot'),
      );
}

/// Mark + "RolePilot" wordmark.
class BrandLockup extends StatelessWidget {
  const BrandLockup({super.key, this.size = 40, this.onBrand = false});
  final double size;
  final bool onBrand; // true when drawn on the brand gradient
  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final base = TextStyle(fontFamily: appFontFamily, fontSize: size * 0.62, fontWeight: FontWeight.w700, letterSpacing: -0.6);
    final mark = BrandMark(size: size);
    return Row(mainAxisSize: MainAxisSize.min, children: [
      ExcludeSemantics(
        child: onBrand
            ? Container(
                padding: const EdgeInsets.all(2.5),
                decoration: BoxDecoration(
                  color: AppBrand.on,
                  borderRadius: BorderRadius.circular(size * 0.27),
                  boxShadow: [BoxShadow(color: AppBrand.end.withValues(alpha: 0.35), blurRadius: 14, offset: const Offset(0, 6))],
                ),
                child: mark,
              )
            : mark,
      ),
      SizedBox(width: size * 0.3),
      Text.rich(
        TextSpan(children: [
          TextSpan(text: 'Role', style: base.copyWith(color: onBrand ? AppBrand.on : c.text)),
          TextSpan(text: 'Pilot', style: base.copyWith(color: onBrand ? AppBrand.on : c.primary)),
        ]),
        semanticsLabel: 'RolePilot',
      ),
    ]);
  }
}

/// Warm gradient header with soft decorative circles; used on sign-in and the home screen.
class GradientHero extends StatelessWidget {
  const GradientHero({super.key, required this.child, this.padding = const EdgeInsets.fromLTRB(24, 24, 24, 32),
      this.radius = 32});
  final Widget child;
  final EdgeInsets padding;
  final double radius;
  @override
  Widget build(BuildContext context) {
    return ClipRRect(
      borderRadius: BorderRadius.circular(radius),
      child: Container(
        decoration: const BoxDecoration(gradient: brandGradient),
        child: Stack(children: [
          Positioned(right: -40, top: -50, child: _Bubble(size: 170, alpha: 0.14)),
          Positioned(left: -30, bottom: -60, child: _Bubble(size: 140, alpha: 0.10)),
          Padding(padding: padding, child: child),
        ]),
      ),
    );
  }
}

class _Bubble extends StatelessWidget {
  const _Bubble({required this.size, required this.alpha});
  final double size;
  final double alpha;
  @override
  Widget build(BuildContext context) => Container(
        width: size,
        height: size,
        decoration: BoxDecoration(shape: BoxShape.circle, color: AppBrand.on.withValues(alpha: alpha)),
      );
}
