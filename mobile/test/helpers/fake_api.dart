import 'dart:convert';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:rolepilot_mobile/core/network/api_client.dart';
import 'package:rolepilot_mobile/core/offline/read_cache.dart';
import 'package:rolepilot_mobile/core/providers.dart';
import 'package:rolepilot_mobile/core/security/biometric_gate.dart';
import 'package:rolepilot_mobile/core/security/token_store.dart';
import 'package:rolepilot_mobile/core/theme/app_theme.dart';

typedef Handler = (int, Object?) Function(RequestOptions req);

/// Routes "METHOD /path" to canned JSON; records every request for assertions.
class FakeAdapter implements HttpClientAdapter {
  FakeAdapter(this.routes);
  final Map<String, Handler> routes;
  final List<RequestOptions> calls = [];

  @override
  Future<ResponseBody> fetch(RequestOptions options, Stream<Uint8List>? requestStream, Future<void>? cancelFuture) async {
    calls.add(options);
    final key = '${options.method} ${options.path}';
    final handler = routes[key] ?? routes.entries.where((e) => _match(e.key, key)).map((e) => e.value).firstOrNull;
    final (status, body) = handler == null ? (404, {'error': {'code': 'not_found', 'message': 'no fake for $key'}}) : handler(options);
    return ResponseBody.fromString(jsonEncode(body), status, headers: {
      Headers.contentTypeHeader: ['application/json'],
    });
  }

  bool _match(String pattern, String key) {
    final p = RegExp('^${pattern.replaceAll(RegExp(r':[a-z_]+'), '[^/]+')}\$');
    return p.hasMatch(key.split('?').first);
  }

  @override
  void close({bool force = false}) {}
}

class MemoryStorage implements SecretStorage {
  final Map<String, String> data = {'rp_access': 'a', 'rp_refresh': 'r'};
  @override
  Future<String?> read(String key) async => data[key];
  @override
  Future<void> write(String key, String value) async => data[key] = value;
  @override
  Future<void> delete(String key) async => data.remove(key);
}

class NoCache extends ReadCache {
  @override
  Future<void> put(String key, Object? data) async {}
  @override
  Future<Object?> get(String key) async => null;
  @override
  Future<void> clear() async {}
}

class RecordingGate implements BiometricGate {
  RecordingGate({this.allow = true});
  bool allow;
  final reasons = <String>[];
  @override
  Future<bool> confirm(String reason) async {
    reasons.add(reason);
    return allow;
  }
}

List<Override> fakeOverrides(FakeAdapter adapter, {BiometricGate? gate}) {
  final tokens = TokenStore(MemoryStorage());
  final dio = Dio(BaseOptions(baseUrl: 'http://test/api/v1'))..httpClientAdapter = adapter;
  return [
    tokenStoreProvider.overrideWithValue(tokens),
    readCacheProvider.overrideWithValue(NoCache()),
    biometricGateProvider.overrideWithValue(gate ?? RecordingGate()),
    apiClientProvider.overrideWithValue(ApiClient(tokens, dio: dio)),
  ];
}

Widget wrap(Widget child, List<Override> overrides, {Brightness brightness = Brightness.light}) => ProviderScope(
      overrides: overrides,
      child: MaterialApp(theme: buildTheme(brightness), home: child),
    );

Map<String, dynamic> dashboardJson({bool paused = false}) => {
      'generated_at': '2026-10-27T10:00:00Z',
      'automation': {'mode': 'manual', 'auto_publish_enabled': false, 'publishing_paused': paused, 'paused_platforms': []},
      'jobs_controls': {'discovery_paused': false, 'preparation_paused': false, 'submissions_paused': paused},
      'upcoming_posts': [],
      'drafts_awaiting_approval': 3,
      'new_topics': 5,
      'publishing_failures': [],
      'accounts': [
        {'id': 'a1', 'platform': 'linkedin', 'display_name': 'Ada', 'authorization_status': 'connected', 'status': 'enabled',
          'sandbox': true}
      ],
      'performance': {'published_total': 1},
      'jobs': {
        'new_matches': 2,
        'top_matches': [{'id': 'j1', 'ref': 'J-101', 'title': 'Frontend Engineer', 'employer': 'Northwind', 'score': 82.0}],
        'applications_awaiting_review': 1,
        'applications_in_progress': 0,
        'deadlines': [],
        'source_health': [{'provider_key': 'fixture', 'display_name': 'Sample listings', 'health': 'healthy', 'paused': false}],
        'last_search': {'at': null, 'status': null},
        'next_searches': ['2026-10-27T17:00:00Z'],
      },
      'unread_notifications': 0,
      'onboarding': {},
    };

Map<String, dynamic> policyJson({bool paused = false}) => {
      'mode': 'manual', 'auto_publish_enabled': false, 'publishing_paused': paused, 'paused_platforms': [], 'auto_platforms': [],
      'auto_categories': [], 'routine_categories': [], 'auto_pillars': [], 'auto_windows': [], 'max_auto_risk': 'low',
      'policy_version': 1,
    };
