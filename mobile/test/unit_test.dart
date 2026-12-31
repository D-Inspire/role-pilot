import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rolepilot_mobile/core/network/api_client.dart';
import 'package:rolepilot_mobile/core/network/api_models.g.dart';
import 'package:rolepilot_mobile/core/offline/read_cache.dart';
import 'package:rolepilot_mobile/core/push/push_service.dart';
import 'package:rolepilot_mobile/core/status.dart';
import 'package:rolepilot_mobile/core/theme/app_tokens.dart';
import 'package:rolepilot_mobile/features/more/presentation/more_screens.dart';

void main() {
  group('status mapping parity with web (§D.3.4)', () {
    test('every status has a label and icon; tones match', () {
      for (final s in ['draft', 'needs_review', 'approved', 'scheduled', 'publishing', 'published', 'failed', 'rejected',
        'cancelled', 'ready_for_review', 'submitted', 'outcome_unknown', 'needs_user_action', 'blocked_suspected_fraud']) {
        expect(statusInfo(s).label, isNotEmpty);
      }
      expect(statusInfo('outcome_unknown').tone, Tone.warning);
      expect(statusInfo('published').tone, Tone.success);
      expect(statusInfo('blocked_suspected_fraud').label, 'Possible scam');
      expect(statusInfo('dismissed').tone, Tone.neutral);
      expect(riskInfo('high').label, 'High risk');
    });

    test('status text colors are the darkened, contrast-safe variants', () {
      final (bg, fg) = toneColors(AppColors.light, Tone.danger);
      expect(bg, AppColors.light.dangerSoft);
      expect(fg, AppColors.light.dangerText);
    });
  });

  group('push payload routing (MOB-006)', () {
    test('maps resource ids to routes, never needs content', () {
      expect(PushService.routeFor({'resource_type': 'job_listing', 'resource_id': 'x'}), '/jobs/x');
      expect(PushService.routeFor({'resource_type': 'application', 'resource_id': 'y'}), '/applications/y');
      expect(PushService.routeFor({'resource_type': 'publishing_job', 'resource_id': 'z'}), '/published');
      expect(PushService.routeFor({}), '/notifications');
    });

    test('server deep links map to mobile routes', () {
      expect(mobileRouteFor('/jobs/abc'), '/jobs/abc');
      expect(mobileRouteFor('/applications/abc'), '/applications/abc');
      expect(mobileRouteFor('/studio/abc'), '/drafts/abc');
      expect(mobileRouteFor('/jobs/sources'), '/jobs-sources');
      expect(mobileRouteFor('/jobs/preferences'), '/jobs-preferences');
      expect(mobileRouteFor('/jobs/import'), '/jobs-import');
      expect(mobileRouteFor('/settings/mailboxes'), '/mailboxes');
      expect(mobileRouteFor('/applications/sent'), '/applications-sent');
      expect(mobileRouteFor('/settings/cv-design'), '/cv-design');
      expect(mobileRouteFor('/knowledge'), '/knowledge');
      expect(mobileRouteFor('/applications'), '/applications');
      expect(mobileRouteFor('/approvals'), '/review');
      expect(mobileRouteFor('/somewhere-else'), '/notifications');
    });
  });

  group('API error mapping', () {
    test('surfaces the server policy code and message', () {
      final e = ApiClient.toApiException(DioException(
        requestOptions: RequestOptions(path: '/x'),
        response: Response(requestOptions: RequestOptions(path: '/x'), statusCode: 422, data: {
          'error': {'code': 'package_changed', 'message': 'The package changed', 'details': {}}
        }),
      ));
      expect(e.code, 'package_changed');
      expect(e.message, 'The package changed');
    });

    test('connection failures are reported as offline', () {
      final e = ApiClient.toApiException(
          DioException(requestOptions: RequestOptions(path: '/x'), type: DioExceptionType.connectionError));
      expect(e.isOffline, isTrue);
    });
  });

  test('generated models parse API payloads', () {
    final n = NotificationOut.fromJson({
      'id': '1', 'type': 'job_match', 'title': 'New match', 'body': '', 'resource_type': 'job_listing', 'resource_id': 'j',
      'item_status': 'new', 'severity': 'info', 'deep_link': '/jobs/j', 'read_at': null, 'created_at': '2026-10-27T00:00:00Z',
    });
    expect(n.deepLink, '/jobs/j');
    expect(n.readAt, isNull);
  });

  test('web read cache lives in memory: only cacheable lists, wiped on sign-out', () async {
    final cache = ReadCache(inMemory: true, dir: () => throw StateError('no file system in a browser'));
    await cache.put('/dashboard', {'a': 1});
    await cache.put('/applications/x', {'secret': true}); // not cacheable
    expect(await cache.get('/dashboard'), {'a': 1});
    expect(await cache.get('/applications/x'), isNull);
    await cache.clear();
    expect(await cache.get('/dashboard'), isNull);
  });
}
