import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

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

/// Native page motion on every platform: pages slide in from the right with a parallax of the page beneath, and an
/// edge swipe takes you back; full-screen flows (`fullscreenDialog`) slide up from the bottom.
/// Honors the system "reduce motion" setting.
class NativePageTransitionsBuilder extends PageTransitionsBuilder {
  const NativePageTransitionsBuilder();
  static const _cupertino = CupertinoPageTransitionsBuilder();
  @override
  Duration get transitionDuration => const Duration(milliseconds: 400);
  @override
  Widget buildTransitions<T>(PageRoute<T> route, BuildContext context, Animation<double> animation,
      Animation<double> secondaryAnimation, Widget child) {
    if (MediaQuery.maybeDisableAnimationsOf(context) ?? false) return child;
    return _cupertino.buildTransitions(route, context, animation, secondaryAnimation, child);
  }
}

/// Status and navigation bar icons that match the theme (transparent bars, edge to edge).
SystemUiOverlayStyle systemBarsFor(Brightness brightness, {bool onBrand = false}) {
  final darkIcons = brightness == Brightness.light && !onBrand;
  return SystemUiOverlayStyle(
    statusBarColor: Colors.transparent,
    systemNavigationBarColor: Colors.transparent,
    systemNavigationBarContrastEnforced: false,
    statusBarIconBrightness: darkIcons ? Brightness.dark : Brightness.light,
    statusBarBrightness: darkIcons ? Brightness.light : Brightness.dark,
    systemNavigationBarIconBrightness: brightness == Brightness.light ? Brightness.dark : Brightness.light,
  );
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
  const transitions = NativePageTransitionsBuilder();
  return base.copyWith(
    scaffoldBackgroundColor: c.bg,
    extensions: [AppPalette(c)],
    splashFactory: InkRipple.splashFactory,
    // Tap feedback is the ripple, without the desktop-style hover and focus highlights.
    highlightColor: Colors.transparent,
    hoverColor: Colors.transparent,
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
    // Compact titles on pushed pages; a hairline shadow appears only once content scrolls underneath.
    appBarTheme: AppBarTheme(
      backgroundColor: c.bg,
      foregroundColor: c.text,
      elevation: 0,
      scrolledUnderElevation: 1.5,
      shadowColor: c.text.withValues(alpha: 0.18),
      centerTitle: false,
      systemOverlayStyle: systemBarsFor(brightness),
      titleTextStyle: TextStyle(fontFamily: appFontFamily, fontSize: AppFontSize.lg, fontWeight: FontWeight.w600, color: c.text,
          letterSpacing: -0.2),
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
      insetPadding: const EdgeInsets.fromLTRB(AppSpacing.s4, 0, AppSpacing.s4, AppSpacing.s4),
    ),
    popupMenuTheme: PopupMenuThemeData(
      color: c.surface,
      elevation: 6,
      shadowColor: c.text.withValues(alpha: 0.2),
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppRadius.md)),
    ),
  );
}
