import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';

import '../network/api_client.dart';

/// Push notifications via FCM/APNs (MOB-006). Payloads from the server carry only ids and short
/// labels — never CV content, tokens or answers. Tapping deep-links to the record.
/// Firebase is optional: without platform config files the app runs fine with in-app notifications.
class PushService {
  PushService(this.api, this.onOpen);
  final ApiClient api;
  final void Function(String route) onOpen;
  final _local = FlutterLocalNotificationsPlugin();
  bool enabled = false;

  Future<void> init() async {
    try {
      await Firebase.initializeApp();
    } catch (e) {
      debugPrint('Push disabled: Firebase not configured (${e.runtimeType})');
      return;
    }
    final messaging = FirebaseMessaging.instance;
    final settings = await messaging.requestPermission();
    if (settings.authorizationStatus == AuthorizationStatus.denied) return;
    await _local.initialize(
      settings: const InitializationSettings(
          android: AndroidInitializationSettings('@mipmap/ic_launcher'), iOS: DarwinInitializationSettings()),
      onDidReceiveNotificationResponse: (r) => r.payload != null ? onOpen(r.payload!) : null,
    );
    // ignore: deprecated_member_use
    final token = await messaging.getToken();
    if (token != null) await register(token);
    // ignore: deprecated_member_use
    messaging.onTokenRefresh.listen(register);
    FirebaseMessaging.onMessage.listen(_showForeground);
    FirebaseMessaging.onMessageOpenedApp.listen((m) => onOpen(routeFor(m.data)));
    final initial = await messaging.getInitialMessage();
    if (initial != null) onOpen(routeFor(initial.data));
    enabled = true;
  }

  Future<void> register(String token) async {
    try {
      await api.post<Map<String, dynamic>>('/devices',
          data: {'platform': defaultTargetPlatform == TargetPlatform.iOS ? 'ios' : 'android', 'token': token});
    } catch (_) {}
  }

  Future<void> _showForeground(RemoteMessage m) async {
    await _local.show(
      id: m.hashCode,
      title: m.notification?.title ?? m.data['title'] as String? ?? 'RolePilot',
      body: m.notification?.body,
      notificationDetails: const NotificationDetails(
          android: AndroidNotificationDetails('rolepilot', 'RolePilot', importance: Importance.defaultImportance)),
      payload: routeFor(m.data),
    );
  }

  /// Map the minimal push payload to an in-app route.
  static String routeFor(Map<String, dynamic> data) {
    final type = data['resource_type'] as String? ?? '';
    final id = data['resource_id'] as String? ?? '';
    return switch (type) {
      'job_listing' when id.isNotEmpty => '/jobs/$id',
      'application' when id.isNotEmpty => '/applications/$id',
      'draft' when id.isNotEmpty => '/drafts/$id',
      'publishing_job' => '/published',
      _ => '/notifications',
    };
  }
}
