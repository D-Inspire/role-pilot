import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'network/api_client.dart';
import 'offline/read_cache.dart';
import 'security/biometric_gate.dart';
import 'security/token_store.dart';

final tokenStoreProvider = Provider<TokenStore>((_) => TokenStore());
final readCacheProvider = Provider<ReadCache>((_) => ReadCache());
final biometricGateProvider = Provider<BiometricGate>((_) => LocalBiometricGate());
final themeModeProvider = StateProvider<ThemeMode>((_) => ThemeMode.system);

enum AuthStatus { unknown, signedIn, signedOut }

class AuthController extends StateNotifier<AuthStatus> {
  AuthController(this.ref) : super(AuthStatus.unknown) {
    _restore();
  }
  final Ref ref;

  Future<void> _restore() async {
    final refresh = await ref.read(tokenStoreProvider).refreshToken();
    state = refresh == null ? AuthStatus.signedOut : AuthStatus.signedIn;
  }

  Future<void> signIn(String email, String password) async {
    final api = ref.read(apiClientProvider);
    final r = await api.post<Map<String, dynamic>>('/auth/login',
        data: {'email': email, 'password': password, 'client': 'mobile'});
    await ref.read(tokenStoreProvider).save(access: r['access_token'] as String, refresh: r['refresh_token'] as String);
    state = AuthStatus.signedIn;
  }

  /// Sign-out wipes tokens and every cached list (MOB-012).
  Future<void> signOut({bool callServer = true}) async {
    if (callServer) {
      try {
        await ref.read(apiClientProvider).post<Map<String, dynamic>>('/auth/logout');
      } catch (_) {}
    }
    await ref.read(tokenStoreProvider).clear();
    await ref.read(readCacheProvider).clear();
    state = AuthStatus.signedOut;
  }
}

final authProvider = StateNotifierProvider<AuthController, AuthStatus>((ref) => AuthController(ref));

final apiClientProvider = Provider<ApiClient>((ref) => ApiClient(ref.read(tokenStoreProvider),
    onSignedOut: () => ref.read(authProvider.notifier).signOut(callServer: false)));

/// Fetches JSON and falls back to the read-only cache when offline (MOB-007).
class CachedResult<T> {
  const CachedResult(this.data, {this.stale = false});
  final T data;
  final bool stale;
}

Future<CachedResult<T>> fetchCached<T>(Ref ref, String path) async {
  final api = ref.read(apiClientProvider);
  final cache = ref.read(readCacheProvider);
  try {
    final data = await api.get<T>(path);
    await cache.put(path, data);
    return CachedResult(data);
  } on ApiException catch (e) {
    if (e.isOffline) {
      final cached = await cache.get(path);
      if (cached != null) return CachedResult(cached as T, stale: true);
    }
    rethrow;
  }
}

final dashboardProvider =
    FutureProvider.autoDispose<CachedResult<Map<String, dynamic>>>((ref) => fetchCached(ref, '/dashboard'));
final policyProvider = FutureProvider.autoDispose<Map<String, dynamic>>(
    (ref) => ref.read(apiClientProvider).get<Map<String, dynamic>>('/publishing/policy'));
final reviewQueueProvider =
    FutureProvider.autoDispose<CachedResult<Map<String, dynamic>>>((ref) => fetchCached(ref, '/approvals/queue'));
final topicsProvider = FutureProvider.autoDispose<CachedResult<List<dynamic>>>((ref) => fetchCached(ref, '/topics'));
final jobsProvider =
    FutureProvider.autoDispose<CachedResult<Map<String, dynamic>>>((ref) => fetchCached(ref, '/jobs?page_size=50'));
final notificationsProvider =
    FutureProvider.autoDispose<CachedResult<List<dynamic>>>((ref) => fetchCached(ref, '/notifications'));
final publishingJobsProvider =
    FutureProvider.autoDispose<CachedResult<List<dynamic>>>((ref) => fetchCached(ref, '/publishing/jobs'));
