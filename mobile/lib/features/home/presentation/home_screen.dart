import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/providers.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/emergency_pause.dart';
import '../../../core/ui/motion.dart';
import '../../../core/ui/widgets.dart';

class HomeScreen extends ConsumerWidget {
  const HomeScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final value = ref.watch(dashboardProvider);
    return Scaffold(
      appBar: AppBar(
        titleSpacing: AppSpacing.s4,
        title: const BrandLockup(size: 30),
        actions: [
          IconButton(tooltip: 'Notifications', icon: const Icon(Icons.notifications_none_rounded),
              onPressed: () => context.push('/notifications')),
          const SizedBox(width: AppSpacing.s2),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: () async {
          ref.invalidate(dashboardProvider);
          ref.invalidate(policyProvider);
        },
        child: AsyncBody(
          value: value,
          onRetry: () => ref.invalidate(dashboardProvider),
          isStale: (d) => d.stale,
          builder: (res) {
            final d = res.data;
            final jobs = Map<String, dynamic>.from(d['jobs'] as Map);
            final automation = Map<String, dynamic>.from(d['automation'] as Map);
            final failures = (d['publishing_failures'] as List).cast<Map>();
            final accounts = (d['accounts'] as List).cast<Map>();
            final children = <Widget>[
              GradientHero(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(_greeting(), style: TextStyle(color: AppBrand.on.withValues(alpha: 0.92), fontWeight: FontWeight.w500)),
                  const SizedBox(height: 2),
                  Text("Here's what needs you today",
                      style: Theme.of(context).textTheme.headlineSmall?.copyWith(color: AppBrand.on)),
                  const SizedBox(height: AppSpacing.s4),
                  IntrinsicHeight(child: Row(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                    Expanded(child: _Stat('Awaiting approval', '${d['drafts_awaiting_approval']}', Icons.task_alt_rounded,
                        () => context.go('/review'))),
                    const SizedBox(width: AppSpacing.s3),
                    Expanded(child: _Stat('New topic ideas', '${d['new_topics'] ?? 0}', Icons.auto_awesome, () => context.go('/topics'))),
                  ])),
                  const SizedBox(height: AppSpacing.s3),
                  IntrinsicHeight(child: Row(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                    Expanded(child: _Stat('New job matches', '${jobs['new_matches']}', Icons.work_rounded, () => context.go('/jobs'))),
                    const SizedBox(width: AppSpacing.s3),
                    Expanded(child: _Stat('Applications to review', '${jobs['applications_awaiting_review']}',
                        Icons.assignment_turned_in_rounded, () => context.go('/review'))),
                  ])),
                ]),
              ),
              const SizedBox(height: AppSpacing.s4),
              if ((d['onboarding'] as Map?)?['completed'] != true) ...[
                SectionCard(
                  title: 'Finish setting up',
                  icon: Icons.flag_rounded,
                  child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                    const Text('Import your conversation exports and approve your profile to get personalised topics.'),
                    const SizedBox(height: AppSpacing.s3),
                    FilledButton(onPressed: () => context.push('/onboarding'), child: const Text('Continue onboarding')),
                  ]),
                ),
                const SizedBox(height: AppSpacing.s4),
              ],
              const EmergencyPauseButton(),
              const SizedBox(height: AppSpacing.s4),
              SectionCard(
                title: 'Automation',
                icon: Icons.bolt_rounded,
                child: Column(children: [
                  _row('Automatic publishing', automation['auto_publish_enabled'] == true ? 'healthy' : 'cancelled',
                      label_: automation['auto_publish_enabled'] == true ? 'On (${automation['mode']})' : 'Off'),
                  _row('Publishing', automation['publishing_paused'] == true ? 'paused' : 'healthy'),
                  _row('Job submissions', (d['jobs_controls'] as Map)['submissions_paused'] == true ? 'paused' : 'healthy'),
                  _row('Job discovery', (d['jobs_controls'] as Map)['discovery_paused'] == true ? 'paused' : 'healthy'),
                ]),
              ),
              const SizedBox(height: AppSpacing.s4),
              SectionCard(
                title: 'Upcoming posts',
                icon: Icons.event_rounded,
                trailing: TextButton(onPressed: () => context.push('/calendar'), child: const Text('Calendar')),
                child: (d['upcoming_posts'] as List).isEmpty
                    ? const Text('Nothing scheduled. Approve a draft and pick a time to schedule it.')
                    : Column(children: [
                        for (final p in (d['upcoming_posts'] as List).cast<Map>())
                          ListTile(
                            contentPadding: EdgeInsets.zero,
                            title: Text('${p['hook'] ?? ''}'.isEmpty ? 'Untitled' : '${p['hook']}', maxLines: 1, overflow: TextOverflow.ellipsis),
                            subtitle: Text('${p['platform']} · ${p['scheduled_at'] != null ? _short(p['scheduled_at'] as String) : ''}'),
                            onTap: () => context.push('/drafts/${p['id']}'),
                          ),
                      ]),
              ),
              const SizedBox(height: AppSpacing.s4),
              SectionCard(
                title: 'Publishing issues',
                icon: Icons.report_gmailerrorred_rounded,
                child: failures.isEmpty
                    ? const Text('No recent failures.')
                    : Column(children: [
                        for (final f in failures)
                          ListTile(contentPadding: EdgeInsets.zero, title: Text('${f['platform']}'),
                              subtitle: Text('${f['error'] ?? ''}'), trailing: StatusChip(f['status'] as String?),
                              onTap: () => context.push('/published')),
                      ]),
              ),
              const SizedBox(height: AppSpacing.s4),
              SectionCard(
                title: 'Top job matches',
                icon: Icons.star_rounded,
                child: Column(children: [
                  for (final j in (jobs['top_matches'] as List).cast<Map>())
                    ListTile(contentPadding: EdgeInsets.zero, title: Text('${j['ref']} · ${j['title']}'),
                        subtitle: Text('${j['employer']}'), trailing: ScoreChip(j['score'] as num),
                        onTap: () => context.push('/jobs/${j['id']}')),
                  if ((jobs['top_matches'] as List).isEmpty) const Text('No matches yet.'),
                ]),
              ),
              const SizedBox(height: AppSpacing.s4),
              SectionCard(
                title: 'Connected accounts',
                icon: Icons.link_rounded,
                trailing: TextButton(onPressed: () => context.push('/accounts'), child: const Text('Manage')),
                child: Column(children: [
                  if (accounts.isEmpty) const Text('No accounts connected yet.'),
                  for (final a in accounts)
                    _row('${a['platform']} · ${a['display_name']}${a['sandbox'] == true ? ' (sandbox)' : ''}',
                        a['status'] == 'enabled' ? a['authorization_status'] as String? : a['status'] as String?),
                ]),
              ),
              const SizedBox(height: AppSpacing.s4),
              SectionCard(
                title: 'Job search',
                icon: Icons.travel_explore_rounded,
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  _row('Last search', (jobs['last_search'] as Map?)?['status'] as String?,
                      label_: (jobs['last_search'] as Map?)?['at'] == null ? 'never' : null),
                  if ((jobs['last_search'] as Map?)?['at'] != null)
                    Text(_short((jobs['last_search'] as Map)['at'] as String), style: Theme.of(context).textTheme.bodySmall),
                  _row('Next scheduled', null,
                      label_: (jobs['next_searches'] as List).isEmpty ? 'paused' : (jobs['next_searches'] as List).map((t) => _short('$t')).join(' · ')),
                  _row('Applications in progress', null, label_: '${jobs['applications_in_progress'] ?? 0}'),
                  for (final dl in (jobs['deadlines'] as List? ?? []).cast<Map>())
                    InkWell(
                      onTap: () => context.push('/applications/${dl['application_id']}'),
                      child: _row('${dl['ref']} deadline', null, label_: _short('${dl['deadline_at']}')),
                    ),
                  for (final s in (jobs['source_health'] as List).cast<Map>())
                    _row('${s['display_name']}', s['paused'] == true ? 'paused' : s['health'] as String?),
                ]),
              ),
            ];
            // Cards glide in one after another; spacers are left as they are.
            var n = 0;
            return ListView(
              padding: const EdgeInsets.fromLTRB(AppSpacing.s4, AppSpacing.s2, AppSpacing.s4, AppSpacing.s6),
              children: [for (final w in children) w is SizedBox ? w : FadeSlideIn(index: n++, child: w)],
            );
          },
        ),
      ),
    );
  }

  static String _greeting() {
    final h = DateTime.now().hour;
    return h < 12 ? 'Good morning' : (h < 17 ? 'Good afternoon' : 'Good evening');
  }

  static String _short(String iso) {
    final d = DateTime.tryParse(iso)?.toLocal();
    return d == null ? iso : '${d.day}/${d.month} ${d.hour.toString().padLeft(2, '0')}:${d.minute.toString().padLeft(2, '0')}';
  }

  Widget _row(String label, String? status, {String? label_}) => _StatusRow(label, status, text: label_);
}

class _StatusRow extends StatelessWidget {
  const _StatusRow(this.label, this.status, {this.text});
  final String label;
  final String? status;
  final String? text;
  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 4),
        child: Row(children: [
          Expanded(child: Text(label)),
          if (text != null) Text(text!) else if (status != null) StatusChip(status),
        ]),
      );
}

/// A frosted stat tile on the gradient hero.
class _Stat extends StatelessWidget {
  const _Stat(this.label, this.value, this.icon, this.onTap);
  final String label;
  final String value;
  final IconData icon;
  final VoidCallback onTap;
  @override
  Widget build(BuildContext context) {
    const on = AppBrand.on;
    return Semantics(
      button: true,
      label: '$label: $value',
      excludeSemantics: true,
      child: PressableScale(
        onTap: onTap,
        child: Container(
          padding: const EdgeInsets.all(AppSpacing.s3 + 2),
          decoration: BoxDecoration(
            color: AppBrand.end.withValues(alpha: 0.32),
            borderRadius: BorderRadius.circular(AppRadius.md),
            border: Border.all(color: on.withValues(alpha: 0.24)),
          ),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              Icon(icon, size: 18, color: on),
              const Spacer(),
              Text(value, style: TextStyle(color: on, fontSize: 24, fontWeight: FontWeight.w700, height: 1)),
            ]),
            const SizedBox(height: AppSpacing.s2),
            Text(label, maxLines: 2, style: TextStyle(color: on.withValues(alpha: 0.92), fontSize: 13, height: 1.25)),
          ]),
        ),
      ),
    );
  }
}
