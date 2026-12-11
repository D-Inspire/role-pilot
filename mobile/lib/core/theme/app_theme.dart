import 'package:flutter/material.dart';

import 'app_tokens.dart';

/// Token colors exposed to widgets via `Theme.of(context).extension<AppPalette>()`.
/// Widgets never hard-code `Color(0x…)` (PRD §D.3.5); the warm mobile palette lives in tokens.json (`mobile`).
@immutable
class AppPalette extends ThemeExtension<AppPalette> {
  const AppPalette(this.c);
  final AppColors c;

  @override
  AppPalette copyWith({AppColors? c}) => AppPalette(c ?? this.c);

  @override
  AppPalette lerp(ThemeExtension<AppPalette>? other, double t) => t < 0.5 ? this : (other as AppPalette? ?? this);
}

extension AppPaletteX on BuildContext {
  AppColors get colors => Theme.of(this).extension<AppPalette>()!.c;
  bool get isDark => Theme.of(this).brightness == Brightness.dark;
}

/// The brand gradient used for hero headers, the logo tile and primary emphasis.
const brandGradient = LinearGradient(
  begin: Alignment.topLeft,
  end: Alignment.bottomRight,
  colors: [AppBrand.start, AppBrand.mid, AppBrand.end],
);

/// Soft, warm elevation for cards and floating surfaces.
List<BoxShadow> softShadow(AppColors c, {double strength = 1}) => [
      BoxShadow(color: c.text.withValues(alpha: 0.035 * strength), blurRadius: 28, spreadRadius: -6, offset: const Offset(0, 8)),
      BoxShadow(color: c.text.withValues(alpha: 0.03 * strength), blurRadius: 3, offset: const Offset(0, 1)),
    ];

/// Fade + gentle slide used for every pushed page. Honors the system "reduce motion" setting.
class SmoothPageTransitionsBuilder extends PageTransitionsBuilder {
  const SmoothPageTransitionsBuilder();
  @override
  Widget buildTransitions<T>(PageRoute<T> route, BuildContext context, Animation<double> animation,
      Animation<double> secondaryAnimation, Widget child) {
    if (MediaQuery.maybeDisableAnimationsOf(context) ?? false) return child;
    final enter = CurvedAnimation(parent: animation, curve: Curves.easeOutCubic, reverseCurve: Curves.easeInCubic);
    final exit = CurvedAnimation(parent: secondaryAnimation, curve: Curves.easeOutCubic);
    return SlideTransition(
      position: Tween(begin: Offset.zero, end: const Offset(-0.06, 0)).animate(exit),
      child: FadeTransition(
        opacity: enter,
        child: SlideTransition(position: Tween(begin: const Offset(0.08, 0), end: Offset.zero).animate(enter), child: child),
      ),
    );
  }
}

ThemeData buildTheme(Brightness brightness) {
  final c = brightness == Brightness.light ? AppColors.light : AppColors.dark;
  final scheme = ColorScheme.fromSeed(seedColor: c.primary, brightness: brightness).copyWith(
    surface: c.surface,
    onSurface: c.text,
    primary: c.primary,
    onPrimary: c.onPrimary,
    primaryContainer: c.primarySoft,
    onPrimaryContainer: c.text,
    secondary: c.accent,
    secondaryContainer: c.accentSoft,
    onSecondaryContainer: c.text,
    error: c.danger,
    outline: c.border,
    outlineVariant: c.border,
    surfaceContainerHighest: c.surfaceMuted,
    surfaceContainerHigh: c.surfaceMuted,
    surfaceContainer: c.surface,
    surfaceContainerLow: c.surface,
    surfaceTint: Colors.transparent,
  );
  final base = ThemeData(useMaterial3: true, colorScheme: scheme, brightness: brightness, fontFamily: appFontFamily);
  final t = base.textTheme.apply(bodyColor: c.text, displayColor: c.text, fontFamily: appFontFamily);
  final pill = RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppRadius.pill));
  final rounded = RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppRadius.md));
  const transitions = SmoothPageTransitionsBuilder();
  return base.copyWith(
    scaffoldBackgroundColor: c.bg,
    extensions: [AppPalette(c)],
    splashFactory: InkSparkle.splashFactory,
    // One consistent, rounded back arrow on every screen (standard and "back to Home" buttons alike).
    actionIconTheme: ActionIconThemeData(backButtonIconBuilder: (_) => const Icon(Icons.arrow_back_rounded)),
    pageTransitionsTheme: const PageTransitionsTheme(builders: {
      TargetPlatform.android: transitions,
      TargetPlatform.iOS: transitions,
      TargetPlatform.fuchsia: transitions,
      TargetPlatform.linux: transitions,
      TargetPlatform.macOS: transitions,
      TargetPlatform.windows: transitions,
    }),
    textTheme: t.copyWith(
      displaySmall: t.displaySmall?.copyWith(fontWeight: FontWeight.w700, letterSpacing: -0.5),
      headlineMedium: t.headlineMedium?.copyWith(fontSize: 28, fontWeight: FontWeight.w700, letterSpacing: -0.5, height: 1.2),
      headlineSmall: t.headlineSmall?.copyWith(fontSize: 22, fontWeight: FontWeight.w700, letterSpacing: -0.3),
      titleLarge: t.titleLarge?.copyWith(fontSize: AppFontSize.xl, fontWeight: FontWeight.w600, letterSpacing: -0.2),
      titleMedium: t.titleMedium?.copyWith(fontSize: AppFontSize.lg, fontWeight: FontWeight.w600),
      titleSmall: t.titleSmall?.copyWith(fontSize: AppFontSize.md, fontWeight: FontWeight.w600),
      bodyLarge: t.bodyLarge?.copyWith(fontSize: AppFontSize.md, height: 1.5),
      bodyMedium: t.bodyMedium?.copyWith(fontSize: AppFontSize.sm + 1, height: 1.5, color: c.text),
      bodySmall: t.bodySmall?.copyWith(fontSize: AppFontSize.sm - 1, height: 1.45, color: c.textMuted),
      labelLarge: t.labelLarge?.copyWith(fontSize: AppFontSize.sm, fontWeight: FontWeight.w600, letterSpacing: 0.1),
    ),
    appBarTheme: AppBarTheme(
      backgroundColor: c.bg,
      foregroundColor: c.text,
      elevation: 0,
      scrolledUnderElevation: 0,
      centerTitle: false,
      titleTextStyle: TextStyle(fontFamily: appFontFamily, fontSize: 22, fontWeight: FontWeight.w700, color: c.text,
          letterSpacing: -0.3),
    ),
    cardTheme: CardThemeData(
      color: c.surface,
      elevation: 0,
      margin: EdgeInsets.zero,
      clipBehavior: Clip.antiAlias,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppRadius.lg), side: BorderSide(color: c.border)),
    ),
    navigationBarTheme: NavigationBarThemeData(
      backgroundColor: c.surface,
      elevation: 0,
      height: 70,
      indicatorColor: c.primarySoft,
      indicatorShape: pill,
      labelBehavior: NavigationDestinationLabelBehavior.alwaysShow,
      iconTheme: WidgetStateProperty.resolveWith((s) =>
          IconThemeData(color: s.contains(WidgetState.selected) ? c.primary : c.textMuted, size: 24)),
      labelTextStyle: WidgetStateProperty.resolveWith((s) => TextStyle(
          fontFamily: appFontFamily,
          fontSize: AppFontSize.xs,
          fontWeight: s.contains(WidgetState.selected) ? FontWeight.w600 : FontWeight.w500,
          color: s.contains(WidgetState.selected) ? c.primary : c.textMuted)),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        backgroundColor: c.primary,
        foregroundColor: c.onPrimary,
        disabledBackgroundColor: c.surfaceMuted,
        disabledForegroundColor: c.textMuted,
        minimumSize: const Size(52, 52),
        padding: const EdgeInsets.symmetric(horizontal: 24),
        textStyle: const TextStyle(fontFamily: appFontFamily, fontSize: AppFontSize.md, fontWeight: FontWeight.w600),
        shape: pill,
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        foregroundColor: c.text,
        minimumSize: const Size(52, 52),
        padding: const EdgeInsets.symmetric(horizontal: 20),
        textStyle: const TextStyle(fontFamily: appFontFamily, fontSize: AppFontSize.sm, fontWeight: FontWeight.w600),
        side: BorderSide(color: c.borderStrong),
        shape: pill,
      ),
    ),
    textButtonTheme: TextButtonThemeData(
      style: TextButton.styleFrom(
        foregroundColor: c.primary,
        minimumSize: const Size(48, 48),
        textStyle: const TextStyle(fontFamily: appFontFamily, fontSize: AppFontSize.sm, fontWeight: FontWeight.w600),
        shape: pill,
      ),
    ),
    iconButtonTheme: IconButtonThemeData(style: IconButton.styleFrom(foregroundColor: c.text, minimumSize: const Size(48, 48))),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: c.surfaceMuted,
      contentPadding: const EdgeInsets.symmetric(horizontal: 18, vertical: 16),
      labelStyle: TextStyle(color: c.textMuted),
      floatingLabelStyle: TextStyle(color: c.primary, fontWeight: FontWeight.w600),
      helperStyle: TextStyle(color: c.textMuted),
      border: OutlineInputBorder(borderRadius: BorderRadius.circular(AppRadius.md), borderSide: BorderSide(color: c.border)),
      enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(AppRadius.md), borderSide: BorderSide(color: c.border)),
      focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(AppRadius.md), borderSide: BorderSide(color: c.focusRing, width: 2)),
      errorBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(AppRadius.md), borderSide: BorderSide(color: c.danger)),
    ),
    chipTheme: ChipThemeData(
      shape: pill,
      side: BorderSide(color: c.border),
      backgroundColor: c.surface,
      selectedColor: c.primarySoft,
      labelStyle: TextStyle(fontFamily: appFontFamily, color: c.text, fontSize: AppFontSize.sm - 1, fontWeight: FontWeight.w500),
      checkmarkColor: c.primary,
    ),
    segmentedButtonTheme: SegmentedButtonThemeData(
      style: SegmentedButton.styleFrom(selectedBackgroundColor: c.primarySoft, selectedForegroundColor: c.text, shape: pill),
    ),
    listTileTheme: ListTileThemeData(shape: rounded, iconColor: c.textMuted),
    switchTheme: SwitchThemeData(
      thumbColor: WidgetStateProperty.resolveWith((s) => s.contains(WidgetState.selected) ? c.onPrimary : c.borderStrong),
      trackColor: WidgetStateProperty.resolveWith((s) => s.contains(WidgetState.selected) ? c.primary : c.surfaceMuted),
      trackOutlineColor: WidgetStateProperty.resolveWith((s) => s.contains(WidgetState.selected) ? c.primary : c.border),
    ),
    checkboxTheme: CheckboxThemeData(shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(6))),
    progressIndicatorTheme: ProgressIndicatorThemeData(color: c.primary, linearTrackColor: c.primarySoft),
    expansionTileTheme: ExpansionTileThemeData(shape: rounded, collapsedShape: rounded, iconColor: c.primary),
    bottomSheetTheme: BottomSheetThemeData(
      backgroundColor: c.surface,
      showDragHandle: true,
      shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(AppRadius.lg))),
    ),
    dialogTheme: DialogThemeData(backgroundColor: c.surface, shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppRadius.lg))),
    dividerTheme: DividerThemeData(color: c.border, space: 1),
    snackBarTheme: SnackBarThemeData(
      backgroundColor: c.text,
      contentTextStyle: TextStyle(fontFamily: appFontFamily, color: c.bg),
      behavior: SnackBarBehavior.floating,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppRadius.md)),
    ),
  );
}
