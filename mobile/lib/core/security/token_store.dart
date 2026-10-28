import 'package:flutter_secure_storage/flutter_secure_storage.dart';

/// Minimal key/value interface for secrets so storage can be swapped in tests.
abstract class SecretStorage {
  Future<String?> read(String key);
  Future<void> write(String key, String value);
  Future<void> delete(String key);
}

/// OS keystore (Keychain / Android Keystore) — the only place tokens are stored (MOB-001).
class KeystoreStorage implements SecretStorage {
  const KeystoreStorage([this._s = const FlutterSecureStorage()]);
  final FlutterSecureStorage _s;
  @override
  Future<String?> read(String key) => _s.read(key: key);
  @override
  Future<void> write(String key, String value) => _s.write(key: key, value: value);
  @override
  Future<void> delete(String key) => _s.delete(key: key);
}

/// Tokens never touch SharedPreferences or logs (MOB-001).
class TokenStore {
  TokenStore([SecretStorage? storage]) : _storage = storage ?? const KeystoreStorage();

  final SecretStorage _storage;
  static const _access = 'rp_access';
  static const _refresh = 'rp_refresh';
  String? _accessCache;

  Future<String?> accessToken() async => _accessCache ??= await _storage.read(_access);
  Future<String?> refreshToken() => _storage.read(_refresh);

  Future<void> save({required String access, required String refresh}) async {
    _accessCache = access;
    await _storage.write(_access, access);
    await _storage.write(_refresh, refresh);
  }

  Future<void> clear() async {
    _accessCache = null;
    await _storage.delete(_access);
    await _storage.delete(_refresh);
  }
}
