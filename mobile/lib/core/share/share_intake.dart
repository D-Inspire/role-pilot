import 'package:flutter/services.dart';

/// Links shared into RolePilot from other apps (Android share sheet, LINK-009) open "Apply from link".
///
/// Shared text is only used to pre-fill the link field — the user still reads, checks and confirms the job.
class ShareIntake {
  ShareIntake(this.open);
  final void Function(String route) open;

  static const channel = MethodChannel('rolepilot/share');
  static final _url = RegExp(r'https?://[^\s<>"]+', caseSensitive: false);

  Future<void> init() async {
    channel.setMethodCallHandler((call) async {
      if (call.method == 'shared') _handle(call.arguments as String?);
    });
    try {
      _handle(await channel.invokeMethod<String>('initial'));
    } on MissingPluginException {
      // iOS and tests: no share channel.
    } on PlatformException {
      // Ignore — sharing is a convenience, never required.
    }
  }

  void _handle(String? shared) {
    final route = routeFor(shared);
    if (route != null) open(route);
  }

  /// "Senior Engineer at Acme https://jobs.example/1 via LinkedIn" → /jobs-import?url=https%3A%2F%2Fjobs.example%2F1
  static String? routeFor(String? shared) {
    final m = _url.firstMatch(shared ?? '');
    if (m == null) return null;
    final url = m.group(0)!.replaceFirst(RegExp(r'[).,;!?\]]+$'), '');
    return '/jobs-import?url=${Uri.encodeQueryComponent(url)}';
  }
}
