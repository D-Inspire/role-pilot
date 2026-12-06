import 'package:flutter/foundation.dart';
import 'package:local_auth/local_auth.dart';

/// Device biometric / passcode check before high-impact actions (MOB-002): approving posts,
/// confirming submissions, pausing/resuming automation, disconnecting accounts.
/// This is a UX safeguard only — the backend still validates every bound confirmation.
abstract class BiometricGate {
  Future<bool> confirm(String reason);
}

class LocalBiometricGate implements BiometricGate {
  LocalBiometricGate([LocalAuthentication? auth]) : _auth = auth ?? LocalAuthentication();
  final LocalAuthentication _auth;

  @override
  Future<bool> confirm(String reason) async {
    if (kIsWeb) return true; // browsers have no device biometrics; server checks still apply
    try {
      if (!await _auth.isDeviceSupported()) return true; // no lock screen configured: server checks still apply
      return await _auth.authenticate(localizedReason: reason);
    } catch (e) {
      debugPrint('biometric check unavailable: ${e.runtimeType}');
      return false;
    }
  }
}

/// Used in tests and debug builds without biometric hardware.
class AlwaysAllowGate implements BiometricGate {
  const AlwaysAllowGate();
  @override
  Future<bool> confirm(String reason) async => true;
}
