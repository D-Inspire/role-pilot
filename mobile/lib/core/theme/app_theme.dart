import 'package:flutter/material.dart';

import 'app_tokens.dart';

/// Token colors exposed to widgets via `Theme.of(context).extension<AppPalette>()`.
/// Widgets never hard-code `Color(0x…)` (PRD §D.3.5).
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
}

ThemeData buildTheme(Brightness brightness) {
  final c = brightness == Brightness.light ? AppColors.light : AppColors.dark;
  final scheme = ColorScheme.fromSeed(seedColor: c.primary, brightness: brightness).copyWith(
    surface: c.surface,
    onSurface: c.text,
    primary: c.primary,
    onPrimary: c.onPrimary,
    secondary: c.accent,
    error: c.danger,
    outline: c.border,
    surfaceContainerHighest: c.surfaceMuted,
  );
  final base = ThemeData(useMaterial3: true, colorScheme: scheme, brightness: brightness, fontFamily: appFontFamily);
  return base.copyWith(
    scaffoldBackgroundColor: c.bg,
    extensions: [AppPalette(c)],
    textTheme: base.textTheme.apply(bodyColor: c.text, displayColor: c.text).copyWith(
          bodyMedium: base.textTheme.bodyMedium?.copyWith(fontSize: AppFontSize.md, height: 1.5, color: c.text),
          bodySmall: base.textTheme.bodySmall?.copyWith(fontSize: AppFontSize.sm, color: c.textMuted),
        ),
    appBarTheme: AppBarTheme(backgroundColor: c.bg, foregroundColor: c.text, elevation: 0, scrolledUnderElevation: 0),
    cardTheme: CardThemeData(
      color: c.surface,
      elevation: 0,
      margin: EdgeInsets.zero,
      shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(AppRadius.md), side: BorderSide(color: c.border)),
    ),
    navigationBarTheme: NavigationBarThemeData(
      backgroundColor: c.surface,
      indicatorColor: c.primarySoft,
      labelTextStyle: WidgetStatePropertyAll(TextStyle(fontSize: AppFontSize.xs, color: c.text)),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        backgroundColor: c.primary,
        foregroundColor: c.onPrimary,
        minimumSize: const Size(48, 48),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppRadius.md)),
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        foregroundColor: c.text,
        minimumSize: const Size(48, 48),
        side: BorderSide(color: c.borderStrong),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppRadius.md)),
      ),
    ),
    textButtonTheme: TextButtonThemeData(style: TextButton.styleFrom(foregroundColor: c.primary, minimumSize: const Size(48, 48))),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: c.surface,
      border: OutlineInputBorder(borderRadius: BorderRadius.circular(AppRadius.md), borderSide: BorderSide(color: c.borderStrong)),
      enabledBorder:
          OutlineInputBorder(borderRadius: BorderRadius.circular(AppRadius.md), borderSide: BorderSide(color: c.borderStrong)),
      focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(AppRadius.md), borderSide: BorderSide(color: c.focusRing, width: 2)),
    ),
    dividerTheme: DividerThemeData(color: c.border, space: 1),
    snackBarTheme: SnackBarThemeData(backgroundColor: c.text, contentTextStyle: TextStyle(color: c.bg)),
  );
}
