import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/providers.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/emergency_pause.dart';
import '../../../core/ui/widgets.dart';

class HomeScreen extends ConsumerWidget {
  const HomeScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final value = ref.watch(dashboardProvider);
    return Scaffold(
      appBar: AppBar(title: const Text('Home'), actions: [
        IconButton(tooltip: 'Notifications', icon: const Icon(Icons.notifications_outlined),
            onPressed: () => context.push('/notifications')),
      ]),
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
            return ListView(padding: const EdgeInsets.all(AppSpacing.s4), children: [
              const EmergencyPauseButton(),
              const SizedBox(height: AppSpacing.s4),
              Row(children: [
                Expanded(child: _Stat('Awaiting approval', '${d['drafts_awaiting_approval']}', () => context.go('/review'))),
                const SizedBox(width: AppSpacing.s3),
                Expanded(child: _Stat('Applications to review', '${jobs['applications_awaiting_review']}', () => context.go('/review'))),
              ]),
              const SizedBox(height: AppSpacing.s3),
              Row(children: [
                Expanded(child: _Stat('New job matches', '${jobs['new_matches']}', () => context.go('/jobs'))),
                const SizedBox(width: AppSpacing.s3),
                Expanded(child: _Stat('Scheduled posts', '${(d['upcoming_posts'] as List).length}', () => context.push('/calendar'))),
              ]),
              const SizedBox(height: AppSpacing.s4),
              SectionCard(
                title: 'Automation',
                child: Column(children: [
                  _row('Automatic publishing', automation['auto_publish_enabled'] == true ? 'healthy' : 'cancelled',
                      label_: automation['auto_publish_enabled'] == true ? 'On' : 'Off'),
                  _row('Publishing', automation['publishing_paused'] == true ? 'paused' : 'healthy'),
                  _row('Job submissions', (d['jobs_controls'] as Map)['submissions_paused'] == true ? 'paused' : 'healthy'),
                ]),
              ),
              const SizedBox(height: AppSpacing.s4),
              SectionCard(
                title: 'Publishing issues',
                child: failures.isEmpty
                    ? const Text('No recent failures.')
                    : Column(children: [
                        for (final f in failures)
                          ListTile(contentPadding: EdgeInsets.zero, title: Text('${f['platform']}'),
                              subtitle: Text('${f['error'] ?? ''}'), trailing: StatusChip(f['status'] as String?),
                              onTap: () => context.push('/drafts/${f['draft_id']}')),
                      ]),
              ),
              const SizedBox(height: AppSpacing.s4),
              SectionCard(
                title: 'Top job matches',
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
                title: 'Health',
                child: Column(children: [
                  for (final a in accounts) _row('${a['platform']} · ${a['display_name']}', a['authorization_status'] as String?),
                  for (final s in (jobs['source_health'] as List).cast<Map>())
                    _row('${s['display_name']}', s['paused'] == true ? 'paused' : s['health'] as String?),
                  _row('Next job search', null, label_: (jobs['next_searches'] as List).isEmpty ? 'paused' : _short(jobs['next_searches'][0] as String)),
                ]),
              ),
            ]);
          },
        ),
      ),
    );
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

class _Stat extends StatelessWidget {
  const _Stat(this.label, this.value, this.onTap);
  final String label;
  final String value;
  final VoidCallback onTap;
  @override
  Widget build(BuildContext context) {
    return SizedBox(
      child: Card(
        child: InkWell(
          onTap: onTap,
          child: Padding(
            padding: const EdgeInsets.all(AppSpacing.s4),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(label, style: Theme.of(context).textTheme.bodySmall),
              const SizedBox(height: 4),
              Text(value, style: Theme.of(context).textTheme.headlineSmall),
            ]),
          ),
        ),
      ),
    );
  }
}
