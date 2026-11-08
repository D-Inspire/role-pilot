import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../../core/network/api_models.g.dart';
import '../../../core/providers.dart';
import '../../../core/status.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/emergency_pause.dart';
import '../../../core/ui/widgets.dart';
import '../../review/presentation/draft_detail_screen.dart';

const webBaseUrl = String.fromEnvironment('WEB_BASE_URL', defaultValue: 'http://localhost:3000');

class MoreScreen extends StatelessWidget {
  const MoreScreen({super.key});
  @override
  Widget build(BuildContext context) {
    final items = [
      (Icons.send_outlined, 'Published posts', '/published'),
      (Icons.calendar_month_outlined, 'Calendar', '/calendar'),
      (Icons.link, 'Connected accounts', '/accounts'),
      (Icons.notifications_outlined, 'Notifications', '/notifications'),
      (Icons.bar_chart, 'Analytics summary', '/analytics'),
      (Icons.monitor_heart_outlined, 'API & Services', '/services'),
      (Icons.settings_outlined, 'Settings & Privacy', '/settings'),
    ];
    return Scaffold(
      appBar: AppBar(title: const Text('More')),
      body: ListView(children: [
        for (final (icon, label, path) in items)
          ListTile(leading: Icon(icon), title: Text(label), trailing: const Icon(Icons.chevron_right), onTap: () => context.push(path)),
      ]),
    );
  }
}

String _when(String? iso) {
  final d = iso == null ? null : DateTime.tryParse(iso)?.toLocal();
  if (d == null) return '—';
  return '${d.year}-${d.month.toString().padLeft(2, '0')}-${d.day.toString().padLeft(2, '0')} '
      '${d.hour.toString().padLeft(2, '0')}:${d.minute.toString().padLeft(2, '0')}';
}

class PublishedScreen extends ConsumerWidget {
  const PublishedScreen({super.key});
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Scaffold(
      appBar: AppBar(title: const Text('Publishing status')),
      body: AsyncBody(
        value: ref.watch(publishingJobsProvider),
        isStale: (d) => d.stale,
        onRetry: () => ref.invalidate(publishingJobsProvider),
        builder: (res) {
          final jobs = res.data.map((j) => PublishingJobOut.fromJson(Map<String, dynamic>.from(j as Map))).toList();
          if (jobs.isEmpty) return const Center(child: Text('No publishing activity yet.'));
          return ListView.separated(
            itemCount: jobs.length,
            separatorBuilder: (_, _) => const Divider(),
            itemBuilder: (_, i) {
              final j = jobs[i];
              return ListTile(
                title: Text('${j.platform} · ${j.trigger == 'auto' ? 'automatic' : 'manual'}'),
                subtitle: Text('${_when(j.publishedAt ?? j.scheduledAt ?? j.createdAt)}${j.lastErrorMessage != null ? '\n${j.lastErrorMessage}' : ''}'),
                trailing: StatusChip(j.status),
                onTap: () => context.push('/drafts/${j.draftId}'),
              );
            },
          );
        },
      ),
    );
  }
}

class CalendarScreen extends ConsumerWidget {
  const CalendarScreen({super.key});
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Scaffold(
      appBar: AppBar(title: const Text('Calendar')),
      body: AsyncBody(
        value: ref.watch(publishingJobsProvider),
        isStale: (d) => d.stale,
        onRetry: () => ref.invalidate(publishingJobsProvider),
        builder: (res) {
          final jobs = res.data
              .map((j) => PublishingJobOut.fromJson(Map<String, dynamic>.from(j as Map)))
              .where((j) => j.scheduledAt != null || j.publishedAt != null)
              .toList()
            ..sort((a, b) => (a.publishedAt ?? a.scheduledAt!).compareTo(b.publishedAt ?? b.scheduledAt!));
          if (jobs.isEmpty) return const Center(child: Text('Nothing scheduled.'));
          return ListView(children: [
            for (final j in jobs)
              ListTile(
                leading: const Icon(Icons.event_outlined),
                title: Text(_when(j.publishedAt ?? j.scheduledAt)),
                subtitle: Text(j.platform),
                trailing: StatusChip(j.status),
                onTap: () => context.push('/drafts/${j.draftId}'),
              ),
          ]);
        },
      ),
    );
  }
}

class AccountsScreen extends ConsumerWidget {
  const AccountsScreen({super.key});
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Scaffold(
      appBar: AppBar(title: const Text('Connected accounts')),
      body: AsyncBody(
        value: ref.watch(accountsProvider),
        onRetry: () => ref.invalidate(accountsProvider),
        builder: (accounts) => ListView(padding: const EdgeInsets.all(AppSpacing.s4), children: [
          const NoticeBox(text: 'Connecting accounts (OAuth) happens on the web app. Status is shown here.'),
          const SizedBox(height: AppSpacing.s3),
          OutlinedButton(
              onPressed: () => launchUrl(Uri.parse('$webBaseUrl/accounts'), mode: LaunchMode.externalApplication),
              child: const Text('Manage on the web')),
          const SizedBox(height: AppSpacing.s3),
          if (accounts.isEmpty) const Text('No accounts connected.'),
          for (final a in accounts)
            ListTile(
              contentPadding: EdgeInsets.zero,
              title: Text('${a.platform} · ${a.displayName}${a.isSandbox ? ' (sandbox)' : ''}'),
              subtitle: Text(a.lastError ?? a.accountType),
              trailing: Wrap(spacing: 6, children: [StatusChip(a.authorizationStatus), if (a.status != 'enabled') StatusChip(a.status)]),
            ),
        ]),
      ),
    );
  }
}

class NotificationsScreen extends ConsumerWidget {
  const NotificationsScreen({super.key});
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Scaffold(
      appBar: AppBar(title: const Text('Notifications'), actions: [
        TextButton(
          onPressed: () async {
            await ref.read(apiClientProvider).post<Map<String, dynamic>>('/notifications/read-all');
            ref.invalidate(notificationsProvider);
          },
          child: const Text('Mark all read'),
        ),
      ]),
      body: AsyncBody(
        value: ref.watch(notificationsProvider),
        isStale: (d) => d.stale,
        onRetry: () => ref.invalidate(notificationsProvider),
        builder: (res) {
          final items = res.data.map((n) => NotificationOut.fromJson(Map<String, dynamic>.from(n as Map))).toList();
          if (items.isEmpty) return const Center(child: Text('No notifications.'));
          return ListView.separated(
            itemCount: items.length,
            separatorBuilder: (_, _) => const Divider(),
            itemBuilder: (_, i) {
              final n = items[i];
              return ListTile(
                title: Text(n.title, style: TextStyle(fontWeight: n.readAt == null ? FontWeight.w600 : FontWeight.w400)),
                subtitle: Text(n.body),
                trailing: ToneChip(tone: n.itemStatus == 'unverified' ? Tone.warning : Tone.neutral, label: n.itemStatus),
                onTap: () {
                  ref.read(apiClientProvider).post<Map<String, dynamic>>('/notifications/${n.id}/read');
                  final link = mobileRouteFor(n.deepLink);
                  if (link != null) context.push(link);
                },
              );
            },
          );
        },
      ),
    );
  }
}

/// Maps server deep links (web paths) to mobile routes.
String? mobileRouteFor(String? deepLink) {
  if (deepLink == null) return null;
  final uri = Uri.parse(deepLink);
  final segs = uri.pathSegments;
  if (segs.length >= 2 && segs[0] == 'jobs' && segs[1] != 'sources') return '/jobs/${segs[1]}';
  if (segs.length >= 2 && segs[0] == 'applications') return '/applications/${segs[1]}';
  if (segs.length >= 2 && segs[0] == 'studio') return '/drafts/${segs[1]}';
  if (segs.isNotEmpty && segs[0] == 'published') return '/published';
  return '/notifications';
}

final analyticsProvider = FutureProvider.autoDispose<Map<String, dynamic>>(
    (ref) => ref.read(apiClientProvider).get<Map<String, dynamic>>('/analytics/overview'));

class AnalyticsScreen extends ConsumerWidget {
  const AnalyticsScreen({super.key});
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Scaffold(
      appBar: AppBar(title: const Text('Analytics')),
      body: AsyncBody(
        value: ref.watch(analyticsProvider),
        onRetry: () => ref.invalidate(analyticsProvider),
        builder: (d) {
          final weeks = (d['over_time'] as List).cast<Map>();
          final c = context.colors;
          return ListView(padding: const EdgeInsets.all(AppSpacing.s4), children: [
            SectionCard(
              title: 'Summary',
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text('Drafts: ${(d['drafts'] as Map)['total']} · edited ${(((d['drafts'] as Map)['edit_rate'] as num) * 100).round()}%'),
                Text('Acceptance: ${(((d['approvals'] as Map)['acceptance_rate'] as num) * 100).round()}%'),
                Text('Published: ${(d['publishing'] as Map)['published']}'),
              ]),
            ),
            const SizedBox(height: AppSpacing.s3),
            SectionCard(
              title: 'Published per week',
              child: SizedBox(
                height: 180,
                child: weeks.isEmpty
                    ? const Center(child: Text('No published posts yet.'))
                    : Semantics(
                        label: 'Bar chart of posts published per week',
                        child: BarChart(BarChartData(
                          gridData: FlGridData(getDrawingHorizontalLine: (_) => FlLine(color: c.border, strokeWidth: 1)),
                          borderData: FlBorderData(show: false),
                          titlesData: const FlTitlesData(topTitles: AxisTitles(), rightTitles: AxisTitles()),
                          barGroups: [
                            for (final (i, w) in weeks.indexed)
                              BarChartGroupData(x: i, barRods: [BarChartRodData(toY: (w['published'] as num).toDouble(), color: c.primary, width: 14)]),
                          ],
                        )),
                      ),
              ),
            ),
            const SizedBox(height: AppSpacing.s3),
            NoticeBox(text: '${(d['performance'] as Map)['note']}'),
            const SizedBox(height: AppSpacing.s3),
            for (final r in (d['recommendations'] as List).cast<Map>()) Text('• ${r['message']}'),
          ]);
        },
      ),
    );
  }
}

final jobPrefsProvider = FutureProvider.autoDispose<JobPreferencesOut>(
    (ref) async => JobPreferencesOut.fromJson(await ref.read(apiClientProvider).get<Map<String, dynamic>>('/jobs/preferences')));

class SettingsScreen extends ConsumerWidget {
  const SettingsScreen({super.key});
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final mode = ref.watch(themeModeProvider);
    final api = ref.read(apiClientProvider);
    Future<void> pauseScope(String scope, bool paused) async {
      if (!await ref.read(biometricGateProvider).confirm(paused ? 'Pause $scope' : 'Resume $scope')) return;
      try {
        await api.post<Map<String, dynamic>>('/jobs/pause', data: {'scope': scope, 'paused': paused});
        ref.invalidate(jobPrefsProvider);
      } catch (e) {
        if (context.mounted) showMessage(context, errorText(e));
      }
    }

    return Scaffold(
      appBar: AppBar(title: const Text('Settings & Privacy')),
      body: ListView(padding: const EdgeInsets.all(AppSpacing.s4), children: [
        const EmergencyPauseButton(),
        const SizedBox(height: AppSpacing.s4),
        SectionCard(
          title: 'Job search',
          child: ref.watch(jobPrefsProvider).when(
            loading: () => const LinearProgressIndicator(),
            error: (e, _) => Text(errorText(e)),
            data: (p) => Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text('Schedule: ${p.runTimes.join(', ')} (${p.timezone})'),
              Text('Next: ${(p.nextRuns ?? []).map(_when).join(' · ')}'),
              SwitchListTile(contentPadding: EdgeInsets.zero, title: const Text('Discovery paused'), value: p.discoveryPaused,
                  onChanged: (v) => pauseScope('discovery', v)),
              SwitchListTile(contentPadding: EdgeInsets.zero, title: const Text('Submissions paused'), value: p.submissionsPaused,
                  onChanged: (v) => pauseScope('submissions', v)),
            ]),
          ),
        ),
        const SizedBox(height: AppSpacing.s4),
        SectionCard(
          title: 'Appearance',
          child: SegmentedButton<ThemeMode>(
            segments: const [
              ButtonSegment(value: ThemeMode.system, label: Text('System')),
              ButtonSegment(value: ThemeMode.light, label: Text('Light')),
              ButtonSegment(value: ThemeMode.dark, label: Text('Dark')),
            ],
            selected: {mode},
            onSelectionChanged: (s) => ref.read(themeModeProvider.notifier).state = s.first,
          ),
        ),
        const SizedBox(height: AppSpacing.s4),
        SectionCard(
          title: 'Privacy',
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            const Text('Imports, deletion and detailed privacy controls are on the web app. Signing out clears all data cached on this device.'),
            const SizedBox(height: 8),
            OutlinedButton(
                onPressed: () => launchUrl(Uri.parse('$webBaseUrl/settings'), mode: LaunchMode.externalApplication),
                child: const Text('Open privacy settings on the web')),
          ]),
        ),
        const SizedBox(height: AppSpacing.s4),
        TextButton(
          onPressed: () async {
            if (await confirmSheet(context, title: 'Sign out?', body: 'Tokens and cached data are removed from this device.',
                confirmLabel: 'Sign out')) {
              await ref.read(authProvider.notifier).signOut();
            }
          },
          child: const Text('Sign out'),
        ),
      ]),
    );
  }
}
