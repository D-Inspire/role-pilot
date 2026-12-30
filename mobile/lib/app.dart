import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'core/providers.dart';
import 'core/push/push_service.dart';
import 'core/routing/router.dart';
import 'core/security/secure_screen.dart';
import 'core/share/share_intake.dart';
import 'core/theme/app_theme.dart';

class RolePilotApp extends ConsumerStatefulWidget {
  const RolePilotApp({super.key, this.enablePush = true});
  final bool enablePush;
  @override
  ConsumerState<RolePilotApp> createState() => _RolePilotAppState();
}

class _RolePilotAppState extends ConsumerState<RolePilotApp> {
  @override
  void initState() {
    super.initState();
    if (widget.enablePush) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        var shareReady = false;
        ref.listenManual(authProvider, (_, status) {
          if (status == AuthStatus.signedIn) {
            PushService(ref.read(apiClientProvider), (route) => ref.read(routerProvider).push(route)).init();
            // A link shared while signed out waits here until sign-in, then opens Apply from link.
            if (!shareReady) {
              shareReady = true;
              ShareIntake((route) => ref.read(routerProvider).push(route)).init();
            }
          }
        }, fireImmediately: true);
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final router = ref.watch(routerProvider);
    return MaterialApp.router(
      title: 'RolePilot',
      debugShowCheckedModeBanner: false,
      theme: buildTheme(Brightness.light),
      darkTheme: buildTheme(Brightness.dark),
      themeMode: ref.watch(themeModeProvider),
      routerConfig: router,
      builder: (context, child) {
        // Honour reduced motion and allow text scaling up to 200% (MOB-010).
        final mq = MediaQuery.of(context);
        return MediaQuery(
          data: mq.copyWith(textScaler: mq.textScaler.clamp(maxScaleFactor: 2.0)),
          child: PrivacyOverlay(child: child ?? const SizedBox.shrink()),
        );
      },
    );
  }
}
