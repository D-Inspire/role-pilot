import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:go_router/go_router.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/motion.dart';

class _Slide {
  const _Slide(this.icon, this.orbit, this.title, this.body);
  final IconData icon;
  final List<IconData> orbit;
  final String title;
  final String body;
}

const _slides = [
  _Slide(Icons.auto_awesome_rounded, [Icons.edit_note_rounded, Icons.event_rounded, Icons.trending_up_rounded],
      'Your voice, amplified', 'RolePilot turns what you know into posts that sound like you. You approve every one.'),
  _Slide(Icons.work_rounded, [Icons.travel_explore_rounded, Icons.verified_rounded, Icons.description_rounded],
      'Remote jobs, verified', 'Roles you can actually apply for, ranked openly, with scam checks and a tailored CV for each.'),
  _Slide(Icons.shield_rounded, [Icons.pause_circle_rounded, Icons.fingerprint_rounded, Icons.lock_rounded],
      'Always in your control', 'Nothing is published or sent without your say-so — and you can pause everything in two taps.'),
];

/// First screen when signed out: swipe through what RolePilot does, then create an account or sign in.
class WelcomeScreen extends StatefulWidget {
  const WelcomeScreen({super.key});
  @override
  State<WelcomeScreen> createState() => _WelcomeScreenState();
}

class _WelcomeScreenState extends State<WelcomeScreen> {
  final _pages = PageController();
  int _page = 0;

  @override
  void dispose() {
    _pages.dispose();
    super.dispose();
  }

  void _next() {
    HapticFeedback.selectionClick();
    if (_page < _slides.length - 1) {
      _pages.nextPage(duration: const Duration(milliseconds: 420), curve: Curves.easeOutCubic);
    } else {
      context.push('/register');
    }
  }

  @override
  Widget build(BuildContext context) {
    final last = _page == _slides.length - 1;
    final bottom = MediaQuery.paddingOf(context).bottom;
    return AnnotatedRegion<SystemUiOverlayStyle>(
      value: systemBarsFor(Brightness.dark, onBrand: true),
      child: Scaffold(
        body: DecoratedBox(
          decoration: const BoxDecoration(gradient: brandGradient),
          child: Stack(children: [
            const Positioned(right: -70, top: -60, child: _Glow(size: 260, alpha: 0.10)),
            const Positioned(left: -90, top: 260, child: _Glow(size: 220, alpha: 0.07)),
            SafeArea(
              bottom: false,
              child: Column(children: [
                Padding(
                  padding: const EdgeInsets.fromLTRB(AppSpacing.s4, AppSpacing.s2, AppSpacing.s2, 0),
                  child: Row(children: [
                    const Hero(tag: 'brand-mark', child: BrandMark(size: 34)),
                    const SizedBox(width: AppSpacing.s2),
                    const Text('RolePilot', style: TextStyle(color: AppBrand.on, fontSize: 18, fontWeight: FontWeight.w700)),
                    const Spacer(),
                    AnimatedOpacity(
                      opacity: last ? 0 : 1,
                      duration: AppMotion.base,
                      child: TextButton(
                        style: TextButton.styleFrom(foregroundColor: AppBrand.on),
                        onPressed: last
                            ? null
                            : () => _pages.animateToPage(_slides.length - 1,
                                duration: const Duration(milliseconds: 500), curve: Curves.easeOutCubic),
                        child: const Text('Skip'),
                      ),
                    ),
                  ]),
                ),
                Expanded(
                  child: PageView.builder(
                    controller: _pages,
                    itemCount: _slides.length,
                    onPageChanged: (i) {
                      HapticFeedback.selectionClick();
                      setState(() => _page = i);
                    },
                    itemBuilder: (_, i) => _SlideView(slide: _slides[i], active: i == _page),
                  ),
                ),
                _Dots(count: _slides.length, index: _page),
                Padding(
                  padding: EdgeInsets.fromLTRB(AppSpacing.s5, AppSpacing.s5, AppSpacing.s5, bottom + AppSpacing.s4),
                  child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                    FilledButton(
                      style: FilledButton.styleFrom(
                        backgroundColor: AppBrand.on,
                        foregroundColor: AppBrand.mid,
                        minimumSize: const Size.fromHeight(56),
                      ),
                      onPressed: _next,
                      child: AnimatedSwitcher(
                        duration: AppMotion.base,
                        child: Text(last ? 'Get started' : 'Next', key: ValueKey(last)),
                      ),
                    ),
                    const SizedBox(height: AppSpacing.s2),
                    TextButton(
                      style: TextButton.styleFrom(foregroundColor: AppBrand.on, minimumSize: const Size.fromHeight(48)),
                      onPressed: () => context.push('/login'),
                      child: const Text('I already have an account'),
                    ),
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

class _SlideView extends StatelessWidget {
  const _SlideView({required this.slide, required this.active});
  final _Slide slide;
  final bool active;
  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context).textTheme;
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: AppSpacing.s6),
      child: Column(mainAxisAlignment: MainAxisAlignment.center, children: [
        Flexible(child: _Illustration(slide: slide, active: active)),
        const SizedBox(height: AppSpacing.s6),
        AnimatedSlide(
          offset: active ? Offset.zero : const Offset(0, 0.25),
          duration: const Duration(milliseconds: 450),
          curve: Curves.easeOutCubic,
          child: AnimatedOpacity(
            opacity: active ? 1 : 0,
            duration: const Duration(milliseconds: 380),
            child: Column(children: [
              Text(slide.title, textAlign: TextAlign.center,
                  style: t.headlineMedium?.copyWith(color: AppBrand.on, fontSize: 30)),
              const SizedBox(height: AppSpacing.s3),
              Text(slide.body, textAlign: TextAlign.center,
                  style: t.bodyLarge?.copyWith(color: AppBrand.on.withValues(alpha: 0.88))),
            ]),
          ),
        ),
      ]),
    );
  }
}

/// A big glowing tile with the slide's icon and three small tiles that settle into orbit around it.
class _Illustration extends StatelessWidget {
  const _Illustration({required this.slide, required this.active});
  final _Slide slide;
  final bool active;
  @override
  Widget build(BuildContext context) {
    const spots = [Alignment(-0.95, -0.55), Alignment(0.95, -0.2), Alignment(-0.6, 0.95)];
    return ExcludeSemantics(
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 300, maxHeight: 300),
        child: AspectRatio(
          aspectRatio: 1,
          child: Stack(alignment: Alignment.center, children: [
            FractionallySizedBox(
              widthFactor: 0.92,
              heightFactor: 0.92,
              child: DecoratedBox(decoration: BoxDecoration(shape: BoxShape.circle, color: AppBrand.on.withValues(alpha: 0.08))),
            ),
            FractionallySizedBox(
              widthFactor: 0.64,
              heightFactor: 0.64,
              child: DecoratedBox(decoration: BoxDecoration(shape: BoxShape.circle, color: AppBrand.on.withValues(alpha: 0.10))),
            ),
            AnimatedScale(
              scale: active ? 1 : 0.7,
              duration: const Duration(milliseconds: 600),
              curve: Curves.easeOutBack,
              child: Container(
                width: 112,
                height: 112,
                decoration: BoxDecoration(
                  color: AppBrand.on,
                  borderRadius: BorderRadius.circular(34),
                  boxShadow: [BoxShadow(color: AppBrand.end.withValues(alpha: 0.45), blurRadius: 36, offset: const Offset(0, 16))],
                ),
                child: Icon(slide.icon, size: 54, color: AppBrand.mid),
              ),
            ),
            for (final (i, icon) in slide.orbit.indexed)
              AnimatedAlign(
                alignment: active ? spots[i] : Alignment.center,
                duration: Duration(milliseconds: 650 + 90 * i),
                curve: Curves.easeOutBack,
                child: AnimatedOpacity(
                  opacity: active ? 1 : 0,
                  duration: const Duration(milliseconds: 400),
                  child: Container(
                    width: 54,
                    height: 54,
                    decoration: BoxDecoration(
                      color: AppBrand.on.withValues(alpha: 0.18),
                      borderRadius: BorderRadius.circular(18),
                      border: Border.all(color: AppBrand.on.withValues(alpha: 0.35)),
                    ),
                    child: Icon(icon, color: AppBrand.on, size: 26),
                  ),
                ),
              ),
          ]),
        ),
      ),
    );
  }
}

class _Dots extends StatelessWidget {
  const _Dots({required this.count, required this.index});
  final int count;
  final int index;
  @override
  Widget build(BuildContext context) => Semantics(
        label: 'Page ${index + 1} of $count',
        child: Row(mainAxisAlignment: MainAxisAlignment.center, children: [
          for (var i = 0; i < count; i++)
            AnimatedContainer(
              duration: const Duration(milliseconds: 300),
              curve: Curves.easeOutCubic,
              margin: const EdgeInsets.symmetric(horizontal: 4),
              width: i == index ? 26 : 8,
              height: 8,
              decoration: BoxDecoration(
                color: AppBrand.on.withValues(alpha: i == index ? 1 : 0.4),
                borderRadius: BorderRadius.circular(4),
              ),
            ),
        ]),
      );
}

class _Glow extends StatelessWidget {
  const _Glow({required this.size, required this.alpha});
  final double size;
  final double alpha;
  @override
  Widget build(BuildContext context) => Container(
        width: size,
        height: size,
        decoration: BoxDecoration(shape: BoxShape.circle, color: AppBrand.on.withValues(alpha: alpha)),
      );
}
