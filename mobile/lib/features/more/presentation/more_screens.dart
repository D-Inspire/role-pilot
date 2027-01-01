import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/network/api_models.g.dart';
import '../../../core/providers.dart';
import '../../../core/status.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/app_bar.dart';
import '../../../core/ui/form_helpers.dart';
import '../../../core/ui/motion.dart';
import '../../../core/ui/widgets.dart';
import '../../review/presentation/draft_detail_screen.dart';

export 'applicant_screen.dart';
export 'settings_screen.dart';

import 'settings_screen.dart' show settingsProvider;

const webBaseUrl = String.fromEnvironment('WEB_BASE_URL', defaultValue: 'https://rolepilot.duckdns.org');

Future<void> confirmSignOut(BuildContext context, WidgetRef ref) async {
  if (await confirmSheet(context, title: 'Sign out?', body: 'Tokens and cached data are removed from this device.',
      confirmLabel: 'Sign out')) {
    await ref.read(authProvider.notifier).signOut();
  }
}

class MoreScreen extends ConsumerWidget {
  const MoreScreen({super.key});
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final sections = [
      ('Content', [
        (Icons.edit_note, 'Content Studio', '/studio'),
        (Icons.send_outlined, 'Published posts', '/published'),
        (Icons.calendar_month_outlined, 'Calendar', '/calendar'),
        (Icons.psychology_outlined, 'My Knowledge', '/knowledge'),
      ]),
      ('Jobs', [
        (Icons.assignment_outlined, 'Applications', '/applications'),
        (Icons.link_rounded, 'Apply from link', '/jobs-import'),
        (Icons.badge_outlined, 'Applicant details', '/applicant'),
        (Icons.mail_outline_rounded, 'Mailboxes', '/mailboxes'),
        (Icons.view_quilt_outlined, 'CV design', '/cv-design'),
        (Icons.tune, 'Job preferences', '/jobs-preferences'),
        (Icons.source_outlined, 'Job sources', '/jobs-sources'),
      ]),
      ('Account', [
        (Icons.link, 'Connected accounts', '/accounts'),
        (Icons.notifications_outlined, 'Notifications', '/notifications'),
        (Icons.bar_chart, 'Analytics', '/analytics'),
        (Icons.monitor_heart_outlined, 'API & Services', '/services'),
        (Icons.flag_outlined, 'Set up RolePilot (onboarding)', '/onboarding'),
        (Icons.settings_outlined, 'Settings & Privacy', '/settings'),
      ]),
    ];
    final c = context.colors;
    return RpTabPage(
      title: 'More',
      children: [
        const FadeSlideIn(child: _ProfileCard()),
        for (final (si, (title, items)) in sections.indexed) ...[
          Padding(
            padding: const EdgeInsets.fromLTRB(AppSpacing.s2, AppSpacing.s5, AppSpacing.s2, AppSpacing.s2),
            child: Text(title.toUpperCase(),
                style: Theme.of(context).textTheme.labelLarge?.copyWith(color: c.textMuted, letterSpacing: 1.1, fontSize: 12)),
          ),
          FadeSlideIn(
            index: si + 1,
            child: Container(
              decoration: BoxDecoration(color: c.surface, borderRadius: BorderRadius.circular(AppRadius.lg), boxShadow: softShadow(c)),
              clipBehavior: Clip.antiAlias,
              child: Material(
                type: MaterialType.transparency,
                child: Column(children: [
                  for (final (i, (icon, label, path)) in items.indexed) ...[
                    if (i > 0) Divider(indent: 64, height: 1, color: c.border.withValues(alpha: 0.6)),
                    ListTile(
                      shape: const RoundedRectangleBorder(),
                      contentPadding: const EdgeInsets.symmetric(horizontal: AppSpacing.s4, vertical: 2),
                      leading: IconBadge(icon, size: 34),
                      title: Text(label, style: const TextStyle(fontWeight: FontWeight.w500)),
                      trailing: Icon(Icons.chevron_right_rounded, color: c.textMuted),
                      onTap: () {
                        HapticFeedback.selectionClick();
                        context.push(path);
                      },
                    ),
                  ],
                ]),
              ),
            ),
          ),
        ],
        const SizedBox(height: AppSpacing.s5),
        FadeSlideIn(
          index: sections.length + 1,
          child: Container(
            decoration: BoxDecoration(color: c.surface, borderRadius: BorderRadius.circular(AppRadius.lg), boxShadow: softShadow(c)),
            clipBehavior: Clip.antiAlias,
            child: Material(
              type: MaterialType.transparency,
              child: ListTile(
                shape: const RoundedRectangleBorder(),
                leading: IconBadge(Icons.logout_rounded, size: 34, tone: Tone.danger),
                title: Text('Sign out', style: TextStyle(color: c.dangerText, fontWeight: FontWeight.w600)),
                onTap: () => confirmSignOut(context, ref),
              ),
            ),
          ),
        ),
        const SizedBox(height: AppSpacing.s4),
        Center(child: Text('RolePilot · your content & career co-pilot', style: Theme.of(context).textTheme.bodySmall)),
      ],
    );
  }
}

/// Who is signed in, with a shortcut to edit the profile.
class _ProfileCard extends ConsumerWidget {
  const _ProfileCard();
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final user = ref.watch(settingsProvider).valueOrNull;
    final name = (user?.displayName ?? '').trim();
    final initials = name.isEmpty
        ? '?'
        : name.split(RegExp(r'\s+')).where((p) => p.isNotEmpty).take(2).map((p) => p[0].toUpperCase()).join();
    return PressableScale(
      onTap: () => context.push('/settings'),
      child: GradientHero(
        radius: AppRadius.lg,
        padding: const EdgeInsets.all(AppSpacing.s4),
        child: Row(children: [
          Container(
            width: 56,
            height: 56,
            alignment: Alignment.center,
            decoration: BoxDecoration(color: AppBrand.on.withValues(alpha: 0.2), shape: BoxShape.circle,
                border: Border.all(color: AppBrand.on.withValues(alpha: 0.5), width: 1.5)),
            child: Text(initials, style: const TextStyle(color: AppBrand.on, fontSize: 20, fontWeight: FontWeight.w700)),
          ),
          const SizedBox(width: AppSpacing.s3),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(name.isEmpty ? 'Your account' : name, maxLines: 1, overflow: TextOverflow.ellipsis,
                  style: const TextStyle(color: AppBrand.on, fontSize: 18, fontWeight: FontWeight.w700)),
              Text(user?.email ?? 'Profile, privacy and appearance', maxLines: 1, overflow: TextOverflow.ellipsis,
                  style: TextStyle(color: AppBrand.on.withValues(alpha: 0.85))),
            ]),
          ),
          const Icon(Icons.chevron_right_rounded, color: AppBrand.on),
        ]),
      ),
    );
  }
}

/// Published posts (web parity: /published) — status filter and resolving unknown outcomes.
class PublishedScreen extends ConsumerStatefulWidget {
  const PublishedScreen({super.key});
  @override
  ConsumerState<PublishedScreen> createState() => _PublishedScreenState();
}

class _PublishedScreenState extends ConsumerState<PublishedScreen> {
  String _status = '';

  Future<void> _act(Future<void> Function() fn) => runAction(context, () async {
        await fn();
        ref.invalidate(publishingJobsProvider);
      });

  @override
  Widget build(BuildContext context) {
    final api = ref.read(apiClientProvider);
    return Scaffold(
      appBar: RpAppBar(title: const Text('Published posts')),
      body: RefreshIndicator(
        onRefresh: () async => ref.invalidate(publishingJobsProvider),
        child: ListView(padding: const EdgeInsets.all(AppSpacing.s4), children: [
          Text('Every publishing attempt and its traceable outcome.', style: Theme.of(context).textTheme.bodySmall),
          const SizedBox(height: AppSpacing.s3),
          LabeledDropdown(label: 'Status', value: _status, options: {
            '': 'All',
            for (final s in ['published', 'scheduled', 'failed', 'outcome_unknown', 'blocked', 'cancelled']) s: humanize(s),
          }, onChanged: (v) => setState(() => _status = v)),
          const SizedBox(height: AppSpacing.s3),
          ref.watch(publishingJobsProvider(_status)).when(
                loading: () => const Center(child: CircularProgressIndicator()),
                error: (e, _) => NoticeBox(text: errorText(e), tone: Tone.danger),
                data: (res) {
                  final jobs = res.data.map((j) => PublishingJobOut.fromJson(Map<String, dynamic>.from(j as Map))).toList();
                  if (jobs.isEmpty) return const Text('No publishing activity yet.');
                  return Column(children: [
                    for (final j in jobs)
                      Padding(
                        padding: const EdgeInsets.only(bottom: AppSpacing.s3),
                        child: SectionCard(
                          title: '${j.platform} · ${j.trigger == 'auto' ? 'automatic' : 'manual'}',
                          trailing: StatusChip(j.status),
                          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                            Text('Revision ${j.revisionNumber} · attempts ${j.attemptCount} · '
                                '${j.publishedAt != null ? 'published ${fmtDate(j.publishedAt)}' : 'scheduled ${fmtDate(j.scheduledAt)}'}',
                                style: Theme.of(context).textTheme.bodySmall),
                            if (j.lastErrorMessage != null) Text(j.lastErrorMessage!),
                            Wrap(spacing: 4, children: [
                              TextButton(onPressed: () => context.push('/drafts/${j.draftId}'), child: const Text('Open draft')),
                              if (j.externalUrl != null && j.externalUrl!.startsWith('https://'))
                                TextButton(onPressed: () => openLink(context, j.externalUrl!), child: const Text('View post')),
                              if (j.status == 'outcome_unknown') ...[
                                OutlinedButton(
                                    onPressed: () => _act(() => api.post<Map<String, dynamic>>('/publishing/jobs/${j.id}/reconcile')),
                                    child: const Text('Check the platform')),
                                TextButton(
                                    onPressed: () => _act(() => api.post<Map<String, dynamic>>('/publishing/jobs/${j.id}/resolve',
                                        data: {'outcome': 'published'})),
                                    child: const Text('It was published')),
                                TextButton(
                                    onPressed: () => _act(() => api.post<Map<String, dynamic>>('/publishing/jobs/${j.id}/resolve',
                                        data: {'outcome': 'not_published'})),
                                    child: const Text("It wasn't published — retry")),
                              ],
                            ]),
                          ]),
                        ),
                      ),
                  ]);
                },
              ),
        ]),
      ),
    );
  }
}

/// Content calendar (web parity: /calendar) — one week at a time, in local time.
class CalendarScreen extends ConsumerStatefulWidget {
  const CalendarScreen({super.key});
  @override
  ConsumerState<CalendarScreen> createState() => _CalendarScreenState();
}

class _CalendarScreenState extends ConsumerState<CalendarScreen> {
  int _offset = 0;

  @override
  Widget build(BuildContext context) {
    final today = DateTime.now();
    final start = DateTime(today.year, today.month, today.day).subtract(Duration(days: today.weekday - 1)).add(Duration(days: _offset * 7));
    final days = [for (var i = 0; i < 7; i++) start.add(Duration(days: i))];
    const weekdays = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
    return Scaffold(
      appBar: RpAppBar(title: const Text('Calendar')),
      body: AsyncBody(
        value: ref.watch(publishingJobsProvider('')),
        isStale: (d) => d.stale,
        onRetry: () => ref.invalidate(publishingJobsProvider),
        builder: (res) {
          final jobs = res.data.map((j) => PublishingJobOut.fromJson(Map<String, dynamic>.from(j as Map))).toList();
          DateTime at(PublishingJobOut j) => DateTime.parse(j.publishedAt ?? j.scheduledAt ?? j.createdAt).toLocal();
          return ListView(padding: const EdgeInsets.all(AppSpacing.s4), children: [
            Text('Scheduled and published posts by day, in your local time.', style: Theme.of(context).textTheme.bodySmall),
            Row(children: [
              TextButton(onPressed: () => setState(() => _offset--), child: const Text('Previous week')),
              TextButton(onPressed: () => setState(() => _offset = 0), child: const Text('This week')),
              TextButton(onPressed: () => setState(() => _offset++), child: const Text('Next week')),
            ]),
            for (final day in days) ...[
              Padding(
                padding: const EdgeInsets.only(top: AppSpacing.s3),
                child: Text('${weekdays[day.weekday - 1]} ${day.day}/${day.month}', style: Theme.of(context).textTheme.titleSmall),
              ),
              ...() {
                final items = jobs.where((j) {
                  final d = at(j);
                  return d.year == day.year && d.month == day.month && d.day == day.day;
                }).toList()
                  ..sort((a, b) => at(a).compareTo(at(b)));
                if (items.isEmpty) return [Text('—', style: Theme.of(context).textTheme.bodySmall)];
                return [
                  for (final j in items)
                    ListTile(
                      dense: true,
                      contentPadding: EdgeInsets.zero,
                      leading: const Icon(Icons.event_outlined),
                      title: Text('${fmtDate(at(j).toIso8601String()).substring(11)} · ${j.platform}'),
                      trailing: StatusChip(j.status),
                      onTap: () => context.push('/drafts/${j.draftId}'),
                    ),
                ];
              }(),
            ],
          ]);
        },
      ),
    );
  }
}

final integrationsProvider = FutureProvider.autoDispose<Map<String, dynamic>>(
    (ref) => ref.read(apiClientProvider).get<Map<String, dynamic>>('/integrations'));

/// Connected accounts (web parity: /accounts). Authorization opens the platform's official page in the browser
/// and returns to the app through its deep link; RolePilot never asks for social passwords.
class AccountsScreen extends ConsumerWidget {
  const AccountsScreen({super.key, this.connected, this.error});
  final String? connected;
  final String? error;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final api = ref.read(apiClientProvider);
    Future<void> act(Future<void> Function() fn, [String? ok]) => runAction(context, () async {
          await fn();
          ref.invalidate(integrationsProvider);
          ref.invalidate(accountsProvider);
        }, ok: ok);
    return Scaffold(
      appBar: RpAppBar(title: const Text('Connected accounts')),
      body: RefreshIndicator(
        onRefresh: () async => ref.invalidate(integrationsProvider),
        child: AsyncBody(
          value: ref.watch(integrationsProvider),
          onRetry: () => ref.invalidate(integrationsProvider),
          builder: (data) {
            final platforms = (data['platforms'] as List).cast<Map>();
            final accounts = (data['accounts'] as List).map((a) => AccountOut.fromJson(Map<String, dynamic>.from(a as Map))).toList();
            return ListView(padding: const EdgeInsets.all(AppSpacing.s4), children: [
              Text('Official APIs only. RolePilot never asks for or stores your social passwords.',
                  style: Theme.of(context).textTheme.bodySmall),
              if (connected != null) ...[const SizedBox(height: 8), NoticeBox(text: 'Connected $connected.', tone: Tone.success)],
              if (error != null) ...[const SizedBox(height: 8), NoticeBox(text: 'Connection failed: $error', tone: Tone.danger)],
              const SizedBox(height: AppSpacing.s3),
              for (final p in platforms) ...[
                SectionCard(
                  title: p['platform'] == 'x' ? 'X' : '${p['platform']}'.replaceFirstMapped(RegExp('^.'), (m) => m[0]!.toUpperCase()),
                  trailing: p['mode'] == 'sandbox' ? const ToneChip(tone: Tone.accent, label: 'Sandbox') : null,
                  child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                    Text('${p['notes']}'),
                    Text('Permissions: ${(p['required_permissions'] as List).join(', ')}', style: Theme.of(context).textTheme.bodySmall),
                    const SizedBox(height: 8),
                    OutlinedButton(
                      onPressed: p['available'] != true
                          ? null
                          : () => act(() async {
                                final r = await api.post<Map<String, dynamic>>('/integrations/${p['platform']}/connect',
                                    query: {'client': 'mobile'});
                                if (context.mounted) await openLink(context, r['authorization_url'] as String);
                              }),
                      child: Text(p['available'] == true ? 'Connect' : 'Add your own app to connect'),
                    ),
                    _OwnAppSection(platform: Map<String, dynamic>.from(p), onChanged: () {
                      ref.invalidate(integrationsProvider);
                      ref.invalidate(accountsProvider);
                    }),
                  ]),
                ),
                const SizedBox(height: AppSpacing.s3),
              ],
              SectionCard(
                title: 'Your accounts',
                child: accounts.isEmpty
                    ? const Text('None connected. Unsupported destinations can always use manual copy.')
                    : Column(children: [
                        for (final a in accounts)
                          Padding(
                            padding: const EdgeInsets.only(bottom: AppSpacing.s3),
                            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                              Text('${a.platform} · ${a.displayName}${a.isSandbox ? ' (sandbox)' : ''}',
                                  style: const TextStyle(fontWeight: FontWeight.w600)),
                              Text('${a.accountType} · verified ${fmtDate(a.lastVerifiedAt)}${a.lastError != null ? ' · ${a.lastError}' : ''}',
                                  style: Theme.of(context).textTheme.bodySmall),
                              Wrap(spacing: 6, runSpacing: 4, crossAxisAlignment: WrapCrossAlignment.center, children: [
                                StatusChip(a.authorizationStatus),
                                StatusChip(a.status == 'enabled' ? 'healthy' : a.status),
                                TextButton(onPressed: () => act(() => api.post<Map<String, dynamic>>('/integrations/${a.id}/verify'), 'Verified.'),
                                    child: const Text('Verify')),
                                TextButton(
                                  onPressed: () => act(() => api.patch<Map<String, dynamic>>('/integrations/${a.id}',
                                      data: {'status': a.status == 'enabled' ? 'paused' : 'enabled'})),
                                  child: Text(a.status == 'enabled' ? 'Pause' : 'Enable'),
                                ),
                                TextButton(
                                  onPressed: () async {
                                    if (!await confirmSheet(context, title: 'Disconnect this account?',
                                        body: 'Access is revoked at the platform where possible, stored tokens are destroyed and scheduled '
                                            "posts to this account are cancelled. Posts already published stay online, and data stored in "
                                            "RolePilot isn't deleted.",
                                        confirmLabel: 'Disconnect', destructive: true)) {
                                      return;
                                    }
                                    await act(() => api.delete<Map<String, dynamic>>('/integrations/${a.id}', query: {'confirm': true}),
                                        'Disconnected.');
                                  },
                                  child: const Text('Disconnect'),
                                ),
                              ]),
                            ]),
                          ),
                      ]),
              ),
            ]);
          },
        ),
      ),
    );
  }
}

/// Bring-your-own developer app for one platform (web parity). Credentials are write-only: the API never returns them.
class _OwnAppSection extends ConsumerStatefulWidget {
  const _OwnAppSection({required this.platform, required this.onChanged});
  final Map<String, dynamic> platform;
  final VoidCallback onChanged;
  @override
  ConsumerState<_OwnAppSection> createState() => _OwnAppSectionState();
}

class _OwnAppSectionState extends ConsumerState<_OwnAppSection> {
  bool _open = false;
  bool _busy = false;
  final _id = TextEditingController();
  final _secret = TextEditingController();

  Future<void> _run(Future<Map<String, dynamic>> Function() fn) async {
    setState(() => _busy = true);
    final ok = await runAction(context, () async {
      final r = await fn();
      if (mounted) showMessage(context, '${r['message']}');
    });
    if (!mounted) return;
    setState(() {
      _busy = false;
      if (ok) {
        _open = false;
        _id.clear();
        _secret.clear();
      }
    });
    if (ok) widget.onChanged();
  }

  @override
  Widget build(BuildContext context) {
    final p = widget.platform;
    final own = Map<String, dynamic>.from((p['own_app'] as Map?) ?? const {});
    final labels = Map<String, dynamic>.from((p['credential_labels'] as Map?) ?? const {});
    final configured = own['configured'] == true;
    final api = ref.read(apiClientProvider);
    final c = context.colors;
    return Container(
      margin: const EdgeInsets.only(top: AppSpacing.s3),
      padding: const EdgeInsets.all(AppSpacing.s3),
      decoration: BoxDecoration(color: c.surfaceMuted, borderRadius: BorderRadius.circular(AppRadius.md)),
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Row(children: [
          Icon(configured ? Icons.verified_rounded : Icons.key_rounded, size: 18, color: configured ? c.successText : c.primary),
          const SizedBox(width: AppSpacing.s2),
          const Expanded(child: Text('Your own developer app', style: TextStyle(fontWeight: FontWeight.w600))),
        ]),
        const SizedBox(height: 4),
        Text(
          configured
              ? 'Using your app (${own['client_id_hint']}). Connections go live through it, tied to your RolePilot account.'
              : p['shared_app_configured'] == true
                  ? "Using RolePilot's shared app. Optionally use your own instead."
                  : 'Optional: register your own app to connect for real and post to your own accounts.',
          style: Theme.of(context).textTheme.bodySmall,
        ),
        AnimatedSize(
          duration: AppMotion.base,
          curve: Curves.easeOutCubic,
          child: !_open
              ? Padding(
                  padding: const EdgeInsets.only(top: AppSpacing.s2),
                  child: Wrap(spacing: 8, children: [
                    OutlinedButton(
                        onPressed: () => setState(() => _open = true),
                        child: Text(configured ? 'Replace credentials' : 'Use my own app')),
                    if (configured)
                      TextButton(
                        onPressed: _busy
                            ? null
                            : () => _run(() => api.delete<Map<String, dynamic>>('/integrations/${p['platform']}/app-credentials')),
                        child: const Text('Remove'),
                      ),
                  ]),
                )
              : Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                  const SizedBox(height: AppSpacing.s3),
                  Text('1. Create an app in the developer portal. 2. Add this redirect URL to it:',
                      style: Theme.of(context).textTheme.bodySmall),
                  const SizedBox(height: 6),
                  Row(children: [
                    Expanded(child: SelectableText('${p['redirect_uri']}', style: const TextStyle(fontSize: 12))),
                    IconButton(
                      tooltip: 'Copy redirect URL',
                      icon: const Icon(Icons.copy_rounded, size: 18),
                      onPressed: () async {
                        await Clipboard.setData(ClipboardData(text: '${p['redirect_uri']}'));
                        if (context.mounted) showMessage(context, 'Redirect URL copied.');
                      },
                    ),
                  ]),
                  TextButton(onPressed: () => openLink(context, '${p['developer_portal']}'), child: const Text('Open developer portal')),
                  TextField(
                      controller: _id,
                      autocorrect: false,
                      onChanged: (_) => setState(() {}),
                      decoration: InputDecoration(labelText: '${labels['client_id'] ?? 'Client ID'}')),
                  const SizedBox(height: AppSpacing.s3),
                  PasswordField(
                      controller: _secret, label: '${labels['client_secret'] ?? 'Client secret'}', autofillHints: const <String>[]),
                  const SizedBox(height: AppSpacing.s3),
                  Row(children: [
                    Expanded(
                      child: FilledButton(
                        onPressed: _busy || _id.text.trim().isEmpty
                            ? null
                            : () => _run(() => api.put<Map<String, dynamic>>('/integrations/${p['platform']}/app-credentials', data: {
                                  'client_id': _id.text.trim(),
                                  'client_secret': _secret.text.trim().isEmpty ? null : _secret.text.trim(),
                                })),
                        child: Text(_busy ? 'Saving…' : 'Save credentials'),
                      ),
                    ),
                    TextButton(onPressed: () => setState(() => _open = false), child: const Text('Cancel')),
                  ]),
                  Text('Stored encrypted and never shown again. Only your account uses them.',
                      style: Theme.of(context).textTheme.bodySmall),
                ]),
        ),
      ]),
    );
  }
}

class NotificationsScreen extends ConsumerWidget {
  const NotificationsScreen({super.key});
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Scaffold(
      appBar: RpAppBar(title: const Text('Notifications'), actions: [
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
                subtitle: Text('${n.body}\n${fmtDate(n.createdAt)}'),
                trailing: ToneChip(
                    tone: switch (n.itemStatus) { 'new' => Tone.info, 'updated' => Tone.accent, 'unverified' => Tone.warning, _ => Tone.neutral },
                    label: n.itemStatus),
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
  if (segs.length >= 2 && segs[0] == 'jobs' && segs[1] == 'sources') return '/jobs-sources';
  if (segs.length >= 2 && segs[0] == 'jobs' && segs[1] == 'preferences') return '/jobs-preferences';
  if (segs.length >= 2 && segs[0] == 'jobs' && segs[1] == 'import') return '/jobs-import';
  if (segs.length >= 2 && segs[0] == 'applications' && segs[1] == 'sent') return '/applications-sent';
  if (segs.length >= 2 && segs[0] == 'settings' && segs[1] == 'mailboxes') return '/mailboxes';
  if (segs.length >= 2 && segs[0] == 'settings' && segs[1] == 'cv-design') return '/cv-design';
  if (segs.length >= 2 && segs[0] == 'jobs') return '/jobs/${segs[1]}';
  if (segs.length >= 2 && segs[0] == 'applications') return '/applications/${segs[1]}';
  if (segs.length >= 2 && segs[0] == 'studio') return '/drafts/${segs[1]}';
  const direct = {'published', 'applications', 'studio', 'knowledge', 'accounts', 'settings', 'calendar', 'analytics',
    'onboarding', 'topics', 'jobs', 'services', 'applicant'};
  if (segs.length == 1 && direct.contains(segs[0])) return '/${segs[0]}';
  if (segs.isNotEmpty && segs[0] == 'approvals') return '/review';
  if (segs.isNotEmpty && segs[0] == 'dashboard') return '/home';
  return '/notifications';
}

final analyticsProvider = FutureProvider.autoDispose<Map<String, dynamic>>(
    (ref) => ref.read(apiClientProvider).get<Map<String, dynamic>>('/analytics/overview'));

/// Analytics (web parity: /analytics).
class AnalyticsScreen extends ConsumerWidget {
  const AnalyticsScreen({super.key});
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    String pct(Object? v) => v == null ? '—' : '${((v as num) * 100).round()}%';
    return Scaffold(
      appBar: RpAppBar(title: const Text('Analytics')),
      body: AsyncBody(
        value: ref.watch(analyticsProvider),
        onRetry: () => ref.invalidate(analyticsProvider),
        builder: (d) {
          final weeks = (d['over_time'] as List).cast<Map>();
          final drafts = d['drafts'] as Map;
          final approvals = d['approvals'] as Map;
          final feedback = (d['feedback'] as Map?) ?? const {};
          final perf = d['performance'] as Map;
          final comparisons = Map<String, dynamic>.from((perf['comparisons'] as Map?) ?? {});
          final costs = d['costs'] as Map?;
          final c = context.colors;
          return ListView(padding: const EdgeInsets.all(AppSpacing.s4), children: [
            Text('How your content performs relative to your own history — not universal benchmarks.',
                style: Theme.of(context).textTheme.bodySmall),
            const SizedBox(height: AppSpacing.s3),
            SectionCard(
              title: 'Summary',
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                KeyValue('Drafts created', '${drafts['total']} (${pct(drafts['edit_rate'])} edited before use)'),
                KeyValue('Acceptance rate', '${pct(approvals['acceptance_rate'])} (${approvals['rejected'] ?? 0} rejected)'),
                KeyValue('Published', '${(d['publishing'] as Map)['published']}'),
                KeyValue('Average rating', '${feedback['average_rating'] ?? '—'} (${feedback['count'] ?? 0} ratings)'),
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
            SectionCard(
              title: 'Performance by group',
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                NoticeBox(text: '${perf['note']}'),
                for (final e in comparisons.entries)
                  if ((e.value as List).isNotEmpty) ...[
                    const SizedBox(height: AppSpacing.s3),
                    Text(humanize(e.key), style: Theme.of(context).textTheme.titleSmall),
                    for (final r in (e.value as List).cast<Map>())
                      Text('${r['key']}: ${r['n']} posts · median ${r['median_engagement']} · '
                          '${r['relative_to_baseline'] ?? '—'}× your median · ${r['reliable'] == true ? 'reliable' : 'too few posts'}',
                          style: Theme.of(context).textTheme.bodySmall),
                  ],
              ]),
            ),
            const SizedBox(height: AppSpacing.s3),
            SectionCard(
              title: 'Recommendations',
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                for (final r in (d['recommendations'] as List).cast<Map>()) Text('• ${r['message']} (${r['confidence'] ?? ''})'),
                const SizedBox(height: 6),
                Text('Recommendations adjust topic ranking and defaults only. They never change your publishing rules.',
                    style: Theme.of(context).textTheme.bodySmall),
              ]),
            ),
            if (costs != null) ...[
              const SizedBox(height: AppSpacing.s3),
              SectionCard(
                title: 'AI cost this month',
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text('\$${(costs['month_to_date_usd'] as num).toStringAsFixed(2)} of \$${(costs['monthly_budget_usd'] as num).toStringAsFixed(2)} budget'
                      '${costs['budget_used_pct'] != null ? ' (${costs['budget_used_pct']}%)' : ''} · provider: ${costs['provider']}'),
                  Text('${costs['note']}', style: Theme.of(context).textTheme.bodySmall),
                ]),
              ),
            ],
          ]);
        },
      ),
    );
  }
}
