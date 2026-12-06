// GENERATED FROM packages/design-tokens/tokens.json — DO NOT EDIT. Run `npm run tokens` in /web.
// ignore_for_file: public_member_api_docs
import 'package:flutter/painting.dart';

class AppColors {
  const AppColors({
    required this.bg,
    required this.surface,
    required this.surfaceMuted,
    required this.border,
    required this.borderStrong,
    required this.text,
    required this.textMuted,
    required this.primary,
    required this.primaryHover,
    required this.primarySoft,
    required this.onPrimary,
    required this.accent,
    required this.accentSoft,
    required this.accentText,
    required this.success,
    required this.successSoft,
    required this.successText,
    required this.warning,
    required this.warningSoft,
    required this.warningText,
    required this.danger,
    required this.dangerSoft,
    required this.dangerText,
    required this.info,
    required this.infoSoft,
    required this.infoText,
    required this.focusRing,
  });

  final Color bg;
  final Color surface;
  final Color surfaceMuted;
  final Color border;
  final Color borderStrong;
  final Color text;
  final Color textMuted;
  final Color primary;
  final Color primaryHover;
  final Color primarySoft;
  final Color onPrimary;
  final Color accent;
  final Color accentSoft;
  final Color accentText;
  final Color success;
  final Color successSoft;
  final Color successText;
  final Color warning;
  final Color warningSoft;
  final Color warningText;
  final Color danger;
  final Color dangerSoft;
  final Color dangerText;
  final Color info;
  final Color infoSoft;
  final Color infoText;
  final Color focusRing;

  static const light = AppColors(
    bg: Color(0xFFFFF8F3),
    surface: Color(0xFFFFFFFF),
    surfaceMuted: Color(0xFFFBEFE7),
    border: Color(0xFFF1E2D7),
    borderStrong: Color(0xFFA88472),
    text: Color(0xFF2A1F1A),
    textMuted: Color(0xFF6B574D),
    primary: Color(0xFFC4472A),
    primaryHover: Color(0xFFA93C23),
    primarySoft: Color(0xFFFDE7DD),
    onPrimary: Color(0xFFFFFFFF),
    accent: Color(0xFFB87414),
    accentSoft: Color(0xFFFDF0DC),
    accentText: Color(0xFF87530C),
    success: Color(0xFF2F8A5C),
    successSoft: Color(0xFFE2F3E9),
    successText: Color(0xFF256E49),
    warning: Color(0xFFA86E0E),
    warningSoft: Color(0xFFFBF0D6),
    warningText: Color(0xFF7E5208),
    danger: Color(0xFFC93A3A),
    dangerSoft: Color(0xFFFBE4E2),
    dangerText: Color(0xFFA12E2C),
    info: Color(0xFF3F72B5),
    infoSoft: Color(0xFFE4EDF9),
    infoText: Color(0xFF2F5C96),
    focusRing: Color(0xFFC4532F),
  );

  static const dark = AppColors(
    bg: Color(0xFF1A1310),
    surface: Color(0xFF251C18),
    surfaceMuted: Color(0xFF30251F),
    border: Color(0xFF43342C),
    borderStrong: Color(0xFF957667),
    text: Color(0xFFF8EEE8),
    textMuted: Color(0xFFCDB9AD),
    primary: Color(0xFFFF8F6B),
    primaryHover: Color(0xFFFFA586),
    primarySoft: Color(0xFF4A2A1F),
    onPrimary: Color(0xFF2A140C),
    accent: Color(0xFFF2B25C),
    accentSoft: Color(0xFF45331A),
    accentText: Color(0xFFF7C77F),
    success: Color(0xFF6FCF97),
    successSoft: Color(0xFF1E3A2A),
    successText: Color(0xFF8FDDB0),
    warning: Color(0xFFE9B44C),
    warningSoft: Color(0xFF3F3117),
    warningText: Color(0xFFF2C975),
    danger: Color(0xFFF07C72),
    dangerSoft: Color(0xFF45201D),
    dangerText: Color(0xFFF59A92),
    info: Color(0xFF80ABE8),
    infoSoft: Color(0xFF1F2C42),
    infoText: Color(0xFF9DBEF0),
    focusRing: Color(0xFFFF9E7D),
  );
}

/// Brand gradient (logo, hero headers, primary call-to-action backgrounds).
class AppBrand {
  static const Color start = Color(0xFFEB6A47);
  static const Color mid = Color(0xFFD94E3F);
  static const Color end = Color(0xFFBC3452);
  /// Text and icons drawn on the brand gradient (same in light and dark mode).
  static const Color on = Color(0xFFFFFFFF);
}

class AppRadius {
  static const double sm = 10;
  static const double md = 16;
  static const double lg = 24;
  static const double pill = 999;
}

class AppSpacing {
  static const double s1 = 4;
  static const double s2 = 8;
  static const double s3 = 12;
  static const double s4 = 16;
  static const double s5 = 24;
  static const double s6 = 32;
  static const double s7 = 48;
}

class AppFontSize {
  static const double xs = 12;
  static const double sm = 14;
  static const double md = 16;
  static const double lg = 18;
  static const double xl = 22;
  static const double xxl = 28;
}

class AppMotion {
  static const Duration fast = Duration(milliseconds: 150);
  static const Duration base = Duration(milliseconds: 220);
}

const String appFontFamily = 'Poppins';
