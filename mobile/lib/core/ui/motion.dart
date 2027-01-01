import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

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
      // Translate outside the opacity box so hit testing follows the moving content while it settles.
      builder: (_, child) => Transform.translate(
        offset: Offset(0, widget.offset * (1 - _t.value)),
        child: Opacity(opacity: _t.value, child: child),
      ),
      child: widget.child,
    );
  }
}

/// Gives anything tappable a soft press-down scale and a light haptic tick, like native apps.
class PressableScale extends StatefulWidget {
  const PressableScale({super.key, required this.child, this.onTap, this.scale = 0.97});
  final Widget child;
  final VoidCallback? onTap;
  final double scale;
  @override
  State<PressableScale> createState() => _PressableScaleState();
}

class _PressableScaleState extends State<PressableScale> {
  bool _down = false;
  @override
  Widget build(BuildContext context) {
    final scale = _down && !_reduceMotion(context) ? widget.scale : 1.0;
    return GestureDetector(
      behavior: HitTestBehavior.opaque,
      onTapDown: widget.onTap == null ? null : (_) => setState(() => _down = true),
      onTapUp: widget.onTap == null ? null : (_) => setState(() => _down = false),
      onTapCancel: () => setState(() => _down = false),
      onTap: widget.onTap == null
          ? null
          : () {
              HapticFeedback.selectionClick();
              widget.onTap!();
            },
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

/// A soft light sweep across placeholder shapes while content loads (instead of a spinner).
class Shimmer extends StatefulWidget {
  const Shimmer({super.key, required this.child});
  final Widget child;
  @override
  State<Shimmer> createState() => _ShimmerState();
}

class _ShimmerState extends State<Shimmer> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(vsync: this, duration: const Duration(milliseconds: 1300))..repeat();

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    if (_reduceMotion(context)) return widget.child;
    final c = context.colors;
    return AnimatedBuilder(
      animation: _c,
      child: widget.child,
      builder: (_, child) => ShaderMask(
        blendMode: BlendMode.srcATop,
        shaderCallback: (rect) => LinearGradient(
          begin: Alignment.centerLeft,
          end: Alignment.centerRight,
          colors: [c.surfaceMuted, c.surface.withValues(alpha: 0.9), c.surfaceMuted],
          stops: const [0.25, 0.5, 0.75],
          transform: _SlideGradient(_c.value),
        ).createShader(rect),
        child: child,
      ),
    );
  }
}

class _SlideGradient extends GradientTransform {
  const _SlideGradient(this.t);
  final double t;
  @override
  Matrix4 transform(Rect bounds, {TextDirection? textDirection}) =>
      Matrix4.translationValues(bounds.width * (t * 2 - 1), 0, 0);
}

/// One rounded placeholder block.
class SkeletonBox extends StatelessWidget {
  const SkeletonBox({super.key, this.width, required this.height, this.radius = AppRadius.sm});
  final double? width;
  final double height;
  final double radius;
  @override
  Widget build(BuildContext context) => Container(
        width: width,
        height: height,
        decoration: BoxDecoration(color: context.colors.surfaceMuted, borderRadius: BorderRadius.circular(radius)),
      );
}

/// Placeholder list shown while a screen loads: rows shaped like the content that is coming.
class SkeletonList extends StatelessWidget {
  const SkeletonList({super.key, this.rows = 6, this.padding = const EdgeInsets.all(AppSpacing.s4)});
  final int rows;
  final EdgeInsets padding;
  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Semantics(
      label: 'Loading',
      child: Shimmer(
        child: Padding(
          padding: padding,
          child: Column(mainAxisSize: MainAxisSize.min, children: [
            for (var i = 0; i < rows; i++)
              Container(
                margin: const EdgeInsets.only(bottom: AppSpacing.s3),
                padding: const EdgeInsets.all(AppSpacing.s4),
                decoration: BoxDecoration(color: c.surface, borderRadius: BorderRadius.circular(AppRadius.lg)),
                child: Row(children: [
                  const SkeletonBox(width: 44, height: 44, radius: 14),
                  const SizedBox(width: AppSpacing.s3),
                  Expanded(
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      FractionallySizedBox(widthFactor: i.isEven ? 0.8 : 0.6, child: const SkeletonBox(height: 14)),
                      const SizedBox(height: AppSpacing.s2),
                      FractionallySizedBox(widthFactor: i.isEven ? 0.5 : 0.7, child: const SkeletonBox(height: 11)),
                    ]),
                  ),
                ]),
              ),
          ]),
        ),
      ),
    );
  }
}

/// A count bubble pinned to the corner of an icon (tab bar, bell). Hidden when [count] is 0.
class CountBadge extends StatelessWidget {
  const CountBadge({super.key, required this.count, required this.child});
  final int count;
  final Widget child;
  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Stack(clipBehavior: Clip.none, children: [
      child,
      Positioned(
        right: -8,
        top: -5,
        child: AnimatedScale(
          scale: count > 0 ? 1 : 0,
          duration: const Duration(milliseconds: 260),
          curve: Curves.easeOutBack,
          child: ExcludeSemantics(
            child: Container(
              constraints: const BoxConstraints(minWidth: 18),
              height: 18,
              padding: const EdgeInsets.symmetric(horizontal: 5),
              alignment: Alignment.center,
              decoration: BoxDecoration(color: c.danger, borderRadius: BorderRadius.circular(9),
                  border: Border.all(color: c.surface, width: 1.5)),
              child: Text(count > 99 ? '99+' : '$count',
                  style: TextStyle(color: AppBrand.on, fontSize: 10, fontWeight: FontWeight.w700, height: 1.1)),
            ),
          ),
        ),
      ),
    ]);
  }
}
