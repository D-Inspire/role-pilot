import 'dart:ui';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

/// Blocks screenshots on Android (FLAG_SECURE via the `rolepilot/secure` channel) while sensitive
/// screens — application review, CV — are visible (MOB-012).
class SecureScreen extends StatefulWidget {
  const SecureScreen({super.key, required this.child});
  final Widget child;

  static const _channel = MethodChannel('rolepilot/secure');

  static Future<void> setSecure(bool on) async {
    try {
      await _channel.invokeMethod<void>(on ? 'enable' : 'disable');
    } on MissingPluginException {
      // iOS and tests: the app-switcher blur (PrivacyOverlay) covers this case.
    } on PlatformException {
      // ignore — best-effort OS feature
    }
  }

  @override
  State<SecureScreen> createState() => _SecureScreenState();
}

class _SecureScreenState extends State<SecureScreen> {
  @override
  void initState() {
    super.initState();
    SecureScreen.setSecure(true);
  }

  @override
  void dispose() {
    SecureScreen.setSecure(false);
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => widget.child;
}

/// Hides app content in the app switcher / when inactive (iOS blur overlay; MOB-012).
class PrivacyOverlay extends StatefulWidget {
  const PrivacyOverlay({super.key, required this.child});
  final Widget child;

  @override
  State<PrivacyOverlay> createState() => _PrivacyOverlayState();
}

class _PrivacyOverlayState extends State<PrivacyOverlay> with WidgetsBindingObserver {
  bool _obscured = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    setState(() => _obscured = state != AppLifecycleState.resumed);
  }

  @override
  Widget build(BuildContext context) {
    return Stack(children: [
      widget.child,
      if (_obscured)
        Positioned.fill(
          child: BackdropFilter(
            filter: ImageFilter.blur(sigmaX: 24, sigmaY: 24),
            child: ColoredBox(color: Theme.of(context).scaffoldBackgroundColor.withValues(alpha: 0.85)),
          ),
        ),
    ]);
  }
}
