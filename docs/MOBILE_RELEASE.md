# Mobile Release Checklist

## Configuration

- `--dart-define=API_BASE_URL=https://api.example.com` (HTTPS only; release builds have no cleartext permission).
- `--dart-define=WEB_BASE_URL=https://app.example.com` (links for web-first flows).
- Push (optional): add `android/app/google-services.json` and `ios/Runner/GoogleService-Info.plist` (git-ignored), then enable APNs in Firebase. Without them the app runs with in-app notifications only.

## Android

1. Create an upload keystore and `android/key.properties` (git-ignored):
   ```
   storeFile=/secure/path/upload.jks
   storePassword=… keyAlias=upload keyPassword=…
   ```
2. Build: `flutter build appbundle --release --dart-define=API_BASE_URL=…`. R8 minification and resource shrinking are on.
3. Play Console data-safety form, declaring:
   - account email;
   - imported conversation content (processed on your server; sent to AI providers only if enabled — see PROVIDERS.md);
   - CVs and application documents (encrypted);
   - device push token.
   Data is encrypted in transit and the user can request deletion.

## iOS

1. Set the team and bundle id (`com.rolepilot.app`) in Xcode, plus the Push Notifications and Keychain Sharing capabilities if needed.
2. `flutter build ipa --release --dart-define=API_BASE_URL=…`.
3. App Store privacy labels mirror the Android data-safety form. Face ID usage text is already in `Info.plist`.

## Before every release

- [ ] `flutter analyze`, `flutter test`, the integration flow, and the goldens are unchanged or reviewed.
- [ ] Contract check: `python packages/openapi/generate_dart.py --check`.
- [ ] Manual test on a real device:
  - [ ] biometric prompt on approve, confirm and pause;
  - [ ] screenshots blocked on application review (Android);
  - [ ] app-switcher blur;
  - [ ] sign-out clears data;
  - [ ] a deep link from a notification opens the record;
  - [ ] offline mode shows cached lists, and every action reports that it needs a connection;
  - [ ] text at 200% shows no clipping.
- [ ] Privacy policy URL is live.
- [ ] Crash reporting is configured: Firebase Crashlytics or Sentry, with PII scrubbing that matches the backend redaction rules.
- [ ] Store submission is a **manual, user-approved step**.

## Deferred

- MOB-011 (P2) share-intent import: needs a share-extension plugin. Until then, users paste URLs into Job sources → Add a listing manually on the web.
