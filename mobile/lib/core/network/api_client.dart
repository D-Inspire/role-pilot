import 'dart:math';

import 'package:dio/dio.dart';

import '../security/token_store.dart';

/// Defaults to the live API. Local development overrides it, e.g. `--dart-define=API_BASE_URL=http://localhost:8000`
/// (USB phone with `adb reverse tcp:8000 tcp:8000`) or `http://10.0.2.2:8000` (Android emulator).
const apiBaseUrl = String.fromEnvironment('API_BASE_URL', defaultValue: 'https://api-rolepilot.duckdns.org');

class ApiException implements Exception {
  ApiException(this.message, {this.code, this.status, this.details = const {}});
  final String message;
  final String? code;
  final int? status;
  final Map<String, dynamic> details;

  bool get isOffline => code == 'offline';

  @override
  String toString() => message;
}

String _hex(int n) {
  final r = Random.secure();
  return List.generate(n, (_) => r.nextInt(16).toRadixString(16)).join();
}

/// Thin client over the FastAPI backend. It never makes policy decisions: it sends the user's
/// request and surfaces the server's answer (MOB-005).
class ApiClient {
  ApiClient(this.tokens, {Dio? dio, void Function()? onSignedOut})
      : _onSignedOut = onSignedOut,
        dio = dio ?? Dio(BaseOptions(baseUrl: '$apiBaseUrl/api/v1', connectTimeout: const Duration(seconds: 15),
            // AI-backed actions (profile analysis, drafting) can take minutes — same budget as the web proxy.
            receiveTimeout: const Duration(minutes: 5))) {
    this.dio.interceptors.add(InterceptorsWrapper(
          onRequest: (options, handler) async {
            final token = await tokens.accessToken();
            if (token != null) options.headers['Authorization'] = 'Bearer $token';
            options.headers['X-Correlation-ID'] = _hex(32);
            handler.next(options);
          },
          onError: (error, handler) async {
            final req = error.requestOptions;
            if (error.response?.statusCode == 401 && req.extra['retried'] != true && !req.path.startsWith('/auth/')) {
              if (await _refresh()) {
                req.extra['retried'] = true;
                req.headers['Authorization'] = 'Bearer ${await tokens.accessToken()}';
                try {
                  return handler.resolve(await this.dio.fetch(req));
                } on DioException catch (e) {
                  return handler.next(e);
                }
              }
              await tokens.clear();
              _onSignedOut?.call();
            }
            handler.next(error);
          },
        ));
  }

  final Dio dio;
  final TokenStore tokens;
  final void Function()? _onSignedOut;
  Future<bool>? _refreshing;

  Future<bool> _refresh() => _refreshing ??= () async {
        try {
          final refresh = await tokens.refreshToken();
          if (refresh == null) return false;
          final r = await Dio(BaseOptions(baseUrl: dio.options.baseUrl))
              .post<Map<String, dynamic>>('/auth/refresh', data: {'refresh_token': refresh});
          await tokens.save(access: r.data!['access_token'] as String, refresh: r.data!['refresh_token'] as String);
          return true;
        } catch (_) {
          return false;
        } finally {
          _refreshing = null;
        }
      }();

  Future<T> get<T>(String path, {Map<String, dynamic>? query}) =>
      _wrap(() => dio.get<T>(path, queryParameters: query));

  Future<T> post<T>(String path, {Object? data, Map<String, dynamic>? query, bool idempotent = false, String? idempotencyKey}) =>
      _wrap(() => dio.post<T>(
      path,
      data: data,
      queryParameters: query,
      options: idempotent || idempotencyKey != null
          ? Options(headers: {'Idempotency-Key': idempotencyKey ?? _hex(32)})
          : null));

  Future<T> patch<T>(String path, {Object? data}) => _wrap(() => dio.patch<T>(path, data: data));
  Future<T> put<T>(String path, {Object? data}) => _wrap(() => dio.put<T>(path, data: data));
  Future<T> delete<T>(String path, {Map<String, dynamic>? query}) => _wrap(() => dio.delete<T>(path, queryParameters: query));

  Future<T> _wrap<T>(Future<Response<T>> Function() call) async {
    try {
      return (await call()).data as T;
    } on DioException catch (e) {
      throw toApiException(e);
    }
  }

  static ApiException toApiException(DioException e) {
    if (e.type == DioExceptionType.connectionError || e.type == DioExceptionType.connectionTimeout) {
      return ApiException('You appear to be offline. Changes need a connection.', code: 'offline');
    }
    final body = e.response?.data;
    if (body is Map && body['error'] is Map) {
      final err = body['error'] as Map;
      return ApiException(err['message']?.toString() ?? 'Request failed',
          code: err['code']?.toString(),
          status: e.response?.statusCode,
          details: Map<String, dynamic>.from((err['details'] as Map?) ?? const {}));
    }
    return ApiException('Something went wrong. Please try again.', status: e.response?.statusCode);
  }
}
