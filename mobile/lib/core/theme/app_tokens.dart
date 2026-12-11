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
    bg: Color(0xFFF3FAF6),
    surface: Color(0xFFFFFFFF),
    surfaceMuted: Color(0xFFE6F2EC),
    border: Color(0xFFD3E6DC),
    borderStrong: Color(0xFF6A9282),
    text: Color(0xFF12261D),
    textMuted: Color(0xFF4A6257),
    primary: Color(0xFF0F6B4F),
    primaryHover: Color(0xFF0B5A42),
    primarySoft: Color(0xFFD4F0E2),
    onPrimary: Color(0xFFFFFFFF),
    accent: Color(0xFFA66B00),
    accentSoft: Color(0xFFFCF1D6),
    accentText: Color(0xFF7A4F00),
    success: Color(0xFF1F8A5A),
    successSoft: Color(0xFFDFF5E9),
    successText: Color(0xFF17683F),
    warning: Color(0xFFA46A00),
    warningSoft: Color(0xFFFBF0D4),
    warningText: Color(0xFF7A4E00),
    danger: Color(0xFFC2413A),
    dangerSoft: Color(0xFFFBE5E2),
    dangerText: Color(0xFF9E2F2A),
    info: Color(0xFF2F6FB0),
    infoSoft: Color(0xFFE2EDF8),
    infoText: Color(0xFF275B92),
    focusRing: Color(0xFF13865F),
  );

  static const dark = AppColors(
    bg: Color(0xFF0B2A20),
    surface: Color(0xFF11362A),
    surfaceMuted: Color(0xFF184235),
    border: Color(0xFF245444),
    borderStrong: Color(0xFF6E9C8A),
    text: Color(0xFFEDF8F2),
    textMuted: Color(0xFFB3D1C4),
    primary: Color(0xFF5EE0A6),
    primaryHover: Color(0xFF82EBBB),
    primarySoft: Color(0xFF155540),
    onPrimary: Color(0xFF062419),
    accent: Color(0xFFF2C14E),
    accentSoft: Color(0xFF4A3D16),
    accentText: Color(0xFFF7D47E),
    success: Color(0xFF6FDDA0),
    successSoft: Color(0xFF164A35),
    successText: Color(0xFF96E9BA),
    warning: Color(0xFFF0BE55),
    warningSoft: Color(0xFF493A17),
    warningText: Color(0xFFF6D27F),
    danger: Color(0xFFF08A80),
    dangerSoft: Color(0xFF4D2522),
    dangerText: Color(0xFFF7A69E),
    info: Color(0xFF86B4EE),
    infoSoft: Color(0xFF1C3A57),
    infoText: Color(0xFFA9CAF4),
    focusRing: Color(0xFF7FE3B5),
  );
}

/// Brand gradient (logo, hero headers, primary call-to-action backgrounds).
class AppBrand {
  static const Color start = Color(0xFF13805B);
  static const Color mid = Color(0xFF0E5E46);
  static const Color end = Color(0xFF08402F);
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
