import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/providers.dart';
import '../../../core/status.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/app_bar.dart';
import '../../../core/ui/emergency_pause.dart';
import '../../../core/ui/motion.dart';
import '../../../core/ui/widgets.dart';

/// Home: a greeting, what needs you now, one-tap shortcuts, swipeable rows of upcoming posts and job matches, and a
/// compact status summary whose details open in a sheet.
class HomeScreen extends ConsumerWidget {
  const HomeScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final value = ref.watch(dashboardProvider);
    final unread = ((value.valueOrNull?.data['unread_notifications'] as num?) ?? 0).toInt();
    return AnnotatedRegion<SystemUiOverlayStyle>(
      value: systemBarsFor(Theme.of(context).brightness),
      child: Scaffold(
        body: RefreshIndicator(
          edgeOffset: MediaQuery.paddingOf(context).top,
          onRefresh: () async {
            HapticFeedback.mediumImpact();
            ref.invalidate(dashboardProvider);
            ref.invalidate(policyProvider);
          },
          child: CustomScrollView(
            physics: const AlwaysScrollableScrollPhysics(),
            slivers: [
              SliverToBoxAdapter(child: SafeArea(bottom: false, child: _Header(unread: unread))),
              SliverPadding(
                padding: const EdgeInsets.only(bottom: AppSpacing.s6),
                sliver: SliverList.list(
                  children: asyncChildren(
                    value,
                    onRetry: () => ref.invalidate(dashboardProvider),
                    isStale: (d) => d.stale,
                    (res) => _content(context, res.data),
                  ).map((w) => w is SkeletonList || w is NoticeBox
                      ? Padding(padding: const EdgeInsets.symmetric(horizontal: AppSpacing.s4), child: w)
                      : w).toList(),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  List<Widget> _content(BuildContext context, Map<String, dynamic> d) {
    final jobs = Map<String, dynamic>.from(d['jobs'] as Map);
    final drafts = ((d['drafts_awaiting_approval'] as num?) ?? 0).toInt();
    final apps = ((jobs['applications_awaiting_review'] as num?) ?? 0).toInt();
    final upcoming = (d['upcoming_posts'] as List).cast<Map>();
    final matches = (jobs['top_matches'] as List).cast<Map>();
    const pad = EdgeInsets.symmetric(horizontal: AppSpacing.s4);
    final sections = <Widget>[
      Padding(padding: pad, child: _FocusCard(waiting: drafts + apps)),
      _Carousel(height: 118, children: [
        _StatCard('Awaiting approval', drafts, Icons.task_alt_rounded, () => context.go('/review')),
        _StatCard('Applications to review', apps, Icons.assignment_turned_in_rounded, () => context.go('/review')),
        _StatCard('New job matches', jobs['new_matches'] as num? ?? 0, Icons.work_rounded, () => context.go('/jobs')),
        _StatCard('New topic ideas', d['new_topics'] as num? ?? 0, Icons.auto_awesome, () => context.go('/topics')),
      ]),
      Padding(
        padding: pad,
        child: Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, crossAxisAlignment: CrossAxisAlignment.start, children: [
          _QuickAction(Icons.link_rounded, 'Apply from link', () => context.push('/jobs-import')),
          _QuickAction(Icons.edit_note_rounded, 'New post', () => context.push('/studio')),
          _QuickAction(Icons.calendar_month_rounded, 'Calendar', () => context.push('/calendar')),
          _QuickAction(Icons.assignment_rounded, 'Applications', () => context.push('/applications')),
        ]),
      ),
      if ((d['onboarding'] as Map?)?['completed'] != true) Padding(padding: pad, child: _SetupBanner()),
      const Padding(padding: pad, child: EmergencyPauseButton()),
      Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        _SectionHeader('Up next', action: 'Calendar', onAction: () => context.push('/calendar')),
        if (upcoming.isEmpty)
          const Padding(padding: pad, child: _QuietCard('Nothing scheduled. Approve a draft and pick a time to schedule it.'))
        else
          _Carousel(height: 132, children: [for (final p in upcoming) _PostCard(p)]),
      ]),
      Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        _SectionHeader('Top job matches', action: 'All jobs', onAction: () => context.go('/jobs')),
        if (matches.isEmpty)
          const Padding(padding: pad, child: _QuietCard('No matches yet.'))
        else
          _Carousel(height: 150, children: [for (final j in matches) _JobCard(j)]),
      ]),
      Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        const _SectionHeader('Status'),
        Padding(padding: pad, child: _StatusSummary(d)),
      ]),
    ];
    return [
      for (final (i, w) in sections.indexed)
        Padding(
          padding: EdgeInsets.only(top: i == 0 ? AppSpacing.s2 : AppSpacing.s5),
          child: FadeSlideIn(index: i, child: w),
        ),
    ];
  }
}

String _greeting() {
  final h = DateTime.now().hour;
  return h < 12 ? 'Good morning' : (h < 17 ? 'Good afternoon' : 'Good evening');
}

String _short(String iso) {
  final d = DateTime.tryParse(iso)?.toLocal();
  return d == null ? iso : '${d.day}/${d.month} ${d.hour.toString().padLeft(2, '0')}:${d.minute.toString().padLeft(2, '0')}';
}

class _Header extends StatelessWidget {
  const _Header({required this.unread});
  final int unread;
  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Padding(
      padding: const EdgeInsets.fromLTRB(AppSpacing.s4, AppSpacing.s3, AppSpacing.s2, AppSpacing.s2),
      child: Row(children: [
        const BrandMark(size: 42),
        const SizedBox(width: AppSpacing.s3),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(_greeting(), style: Theme.of(context).textTheme.bodySmall?.copyWith(color: c.textMuted)),
            Text('Your day at a glance', style: Theme.of(context).textTheme.titleLarge, maxLines: 1, overflow: TextOverflow.ellipsis),
          ]),
        ),
        IconButton(
          tooltip: 'Notifications',
          style: IconButton.styleFrom(backgroundColor: c.surface),
          icon: CountBadge(count: unread, child: const Icon(Icons.notifications_none_rounded)),
          onPressed: () => context.push('/notifications'),
        ),
        const SizedBox(width: AppSpacing.s2),
      ]),
    );
  }
}

/// The one thing to do next, on the brand gradient.
class _FocusCard extends StatelessWidget {
  const _FocusCard({required this.waiting});
  final int waiting;
  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context).textTheme;
    final clear = waiting == 0;
    return GradientHero(
      radius: 28,
      padding: const EdgeInsets.all(AppSpacing.s5),
      child: Row(children: [
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(clear ? 'All caught up' : '$waiting waiting for you',
                style: t.headlineSmall?.copyWith(color: AppBrand.on)),
            const SizedBox(height: AppSpacing.s1),
            Text(clear ? 'New drafts and applications will appear here for your decision.'
                : 'Drafts and applications need your approval before anything goes out.',
                style: t.bodySmall?.copyWith(color: AppBrand.on.withValues(alpha: 0.88))),
            const SizedBox(height: AppSpacing.s4),
            FilledButton.icon(
              style: FilledButton.styleFrom(
                backgroundColor: AppBrand.on,
                foregroundColor: AppBrand.mid,
                minimumSize: const Size(0, 44),
                padding: const EdgeInsets.symmetric(horizontal: AppSpacing.s4),
              ),
              onPressed: () {
                HapticFeedback.selectionClick();
                context.go('/review');
              },
              icon: const Icon(Icons.arrow_forward_rounded, size: 18),
              label: Text(clear ? 'Open queue' : 'Start reviewing'),
            ),
          ]),
        ),
        const SizedBox(width: AppSpacing.s3),
        ExcludeSemantics(
          child: Container(
            width: 64,
            height: 64,
            decoration: BoxDecoration(color: AppBrand.on.withValues(alpha: 0.16), borderRadius: BorderRadius.circular(20)),
            child: Icon(clear ? Icons.celebration_rounded : Icons.inbox_rounded, color: AppBrand.on, size: 32),
          ),
        ),
      ]),
    );
  }
}

/// A horizontally swipeable row that bleeds to the screen edges.
class _Carousel extends StatelessWidget {
  const _Carousel({required this.height, required this.children});
  final double height;
  final List<Widget> children;
  @override
  Widget build(BuildContext context) => SizedBox(
        height: height,
        child: ListView.separated(
          scrollDirection: Axis.horizontal,
          physics: const BouncingScrollPhysics(),
          padding: const EdgeInsets.symmetric(horizontal: AppSpacing.s4),
          itemCount: children.length,
          separatorBuilder: (_, _) => const SizedBox(width: AppSpacing.s3),
          itemBuilder: (_, i) => children[i],
        ),
      );
}

class _StatCard extends StatelessWidget {
  const _StatCard(this.label, this.value, this.icon, this.onTap);
  final String label;
  final num value;
  final IconData icon;
  final VoidCallback onTap;
  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Semantics(
      button: true,
      label: '$label: $value',
      excludeSemantics: true,
      child: PressableScale(
        onTap: onTap,
        child: Container(
          width: 148,
          padding: const EdgeInsets.all(AppSpacing.s4),
          decoration: BoxDecoration(color: c.surface, borderRadius: BorderRadius.circular(AppRadius.lg), boxShadow: softShadow(c)),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              IconBadge(icon, size: 32),
              const Spacer(),
              Text('$value', style: Theme.of(context).textTheme.headlineSmall?.copyWith(height: 1)),
            ]),
            const Spacer(),
            Text(label, maxLines: 2, style: Theme.of(context).textTheme.bodySmall?.copyWith(color: c.text, height: 1.25)),
          ]),
        ),
      ),
    );
  }
}

class _QuickAction extends StatelessWidget {
  const _QuickAction(this.icon, this.label, this.onTap);
  final IconData icon;
  final String label;
  final VoidCallback onTap;
  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Semantics(
      button: true,
      label: label,
      excludeSemantics: true,
      child: PressableScale(
        onTap: onTap,
        scale: 0.92,
        child: SizedBox(
          width: 78,
          child: Column(children: [
            Container(
              width: 58,
              height: 58,
              decoration: BoxDecoration(color: c.surface, borderRadius: BorderRadius.circular(20), boxShadow: softShadow(c)),
              child: Icon(icon, color: c.primary, size: 26),
            ),
            const SizedBox(height: AppSpacing.s2),
            Text(label, textAlign: TextAlign.center, maxLines: 2,
                style: Theme.of(context).textTheme.bodySmall?.copyWith(color: c.text, fontWeight: FontWeight.w500, height: 1.2)),
          ]),
        ),
      ),
    );
  }
}

class _SetupBanner extends StatelessWidget {
  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return PressableScale(
      onTap: () => context.push('/onboarding'),
      child: Container(
        padding: const EdgeInsets.all(AppSpacing.s4),
        decoration: BoxDecoration(
          color: c.accentSoft,
          borderRadius: BorderRadius.circular(AppRadius.lg),
          border: Border.all(color: c.accent.withValues(alpha: 0.25)),
        ),
        child: Row(children: [
          const IconBadge(Icons.flag_rounded, tone: Tone.warning),
          const SizedBox(width: AppSpacing.s3),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text('Finish setting up', style: Theme.of(context).textTheme.titleSmall),
              Text('Import your conversations and approve your profile for personalised topics.',
                  style: Theme.of(context).textTheme.bodySmall),
            ]),
          ),
          Icon(Icons.chevron_right_rounded, color: c.textMuted),
        ]),
      ),
    );
  }
}

class _SectionHeader extends StatelessWidget {
  const _SectionHeader(this.title, {this.action, this.onAction});
  final String title;
  final String? action;
  final VoidCallback? onAction;
  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.fromLTRB(AppSpacing.s4, 0, AppSpacing.s2, AppSpacing.s2),
        child: SizedBox(
          height: 40,
          child: Row(children: [
            Expanded(child: Semantics(header: true, child: Text(title, style: Theme.of(context).textTheme.titleMedium))),
            if (action != null) TextButton(onPressed: onAction, child: Text(action!)),
          ]),
        ),
      );
}

class _QuietCard extends StatelessWidget {
  const _QuietCard(this.text);
  final String text;
  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Container(
      padding: const EdgeInsets.all(AppSpacing.s4),
      decoration: BoxDecoration(color: c.surface, borderRadius: BorderRadius.circular(AppRadius.lg)),
      child: Text(text, style: Theme.of(context).textTheme.bodySmall),
    );
  }
}

class _PostCard extends StatelessWidget {
  const _PostCard(this.p);
  final Map p;
  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final hook = '${p['hook'] ?? ''}';
    return PressableScale(
      onTap: () => context.push('/drafts/${p['id']}'),
      child: Container(
        width: 240,
        padding: const EdgeInsets.all(AppSpacing.s4),
        decoration: BoxDecoration(color: c.surface, borderRadius: BorderRadius.circular(AppRadius.lg), boxShadow: softShadow(c)),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [
            Icon(Icons.schedule_rounded, size: 16, color: c.primary),
            const SizedBox(width: AppSpacing.s1),
            Expanded(
              child: Text(p['scheduled_at'] != null ? _short(p['scheduled_at'] as String) : 'Scheduled',
                  style: Theme.of(context).textTheme.labelLarge?.copyWith(color: c.primary)),
            ),
            ToneChip(tone: Tone.neutral, label: '${p['platform']}'),
          ]),
          const SizedBox(height: AppSpacing.s3),
          Text(hook.isEmpty ? 'Untitled' : hook, maxLines: 3, overflow: TextOverflow.ellipsis,
              style: Theme.of(context).textTheme.bodyMedium?.copyWith(fontWeight: FontWeight.w500)),
        ]),
      ),
    );
  }
}

class _JobCard extends StatelessWidget {
  const _JobCard(this.j);
  final Map j;
  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return PressableScale(
      onTap: () => context.push('/jobs/${j['id']}'),
      child: Container(
        width: 236,
        padding: const EdgeInsets.all(AppSpacing.s4),
        decoration: BoxDecoration(color: c.surface, borderRadius: BorderRadius.circular(AppRadius.lg), boxShadow: softShadow(c)),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [
            const IconBadge(Icons.business_center_rounded, size: 34),
            const Spacer(),
            ScoreChip(j['score'] as num),
          ]),
          const SizedBox(height: AppSpacing.s3),
          Text('${j['title']}', maxLines: 2, overflow: TextOverflow.ellipsis, style: Theme.of(context).textTheme.titleSmall),
          const Spacer(),
          Text('${j['ref']} · ${j['employer']}', maxLines: 1, overflow: TextOverflow.ellipsis,
              style: Theme.of(context).textTheme.bodySmall),
        ]),
      ),
    );
  }
}

/// Four headline rows; tapping opens the full status sheet.
class _StatusSummary extends StatelessWidget {
  const _StatusSummary(this.d);
  final Map<String, dynamic> d;
  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final automation = Map<String, dynamic>.from(d['automation'] as Map);
    final controls = d['jobs_controls'] as Map;
    final failures = (d['publishing_failures'] as List).length;
    final accounts = (d['accounts'] as List).length;
    final auto = automation['auto_publish_enabled'] == true;
    final rows = <(IconData, String, Widget)>[
      if (failures > 0)
        (Icons.report_gmailerrorred_rounded, 'Publishing issues', ToneChip(tone: Tone.danger, label: '$failures failed')),
      (Icons.bolt_rounded, 'Automatic publishing', Text(auto ? 'On (${automation['mode']})' : 'Off')),
      (Icons.send_rounded, 'Publishing', StatusChip(automation['publishing_paused'] == true ? 'paused' : 'healthy')),
      (Icons.travel_explore_rounded, 'Job submissions', StatusChip(controls['submissions_paused'] == true ? 'paused' : 'healthy')),
      (Icons.link_rounded, 'Connected accounts', Text('$accounts')),
    ];
    return Container(
      decoration: BoxDecoration(color: c.surface, borderRadius: BorderRadius.circular(AppRadius.lg), boxShadow: softShadow(c)),
      clipBehavior: Clip.antiAlias,
      child: Material(
        type: MaterialType.transparency,
        child: Column(children: [
          for (final (i, (icon, label, trailing)) in rows.indexed) ...[
            if (i > 0) Divider(indent: 56, height: 1, color: c.border.withValues(alpha: 0.6)),
            ListTile(
              dense: true,
              leading: Icon(icon, color: c.textMuted, size: 22),
              title: Text(label, style: Theme.of(context).textTheme.bodyMedium),
              trailing: trailing,
              onTap: () => _showStatusSheet(context, d),
            ),
          ],
          Divider(height: 1, color: c.border.withValues(alpha: 0.6)),
          ListTile(
            dense: true,
            title: Text('See full status', style: TextStyle(color: c.primary, fontWeight: FontWeight.w600)),
            trailing: Icon(Icons.chevron_right_rounded, color: c.primary),
            onTap: () => _showStatusSheet(context, d),
          ),
        ]),
      ),
    );
  }
}

void _showStatusSheet(BuildContext context, Map<String, dynamic> d) {
  HapticFeedback.selectionClick();
  final jobs = Map<String, dynamic>.from(d['jobs'] as Map);
  final automation = Map<String, dynamic>.from(d['automation'] as Map);
  final failures = (d['publishing_failures'] as List).cast<Map>();
  final accounts = (d['accounts'] as List).cast<Map>();
  showModalBottomSheet<void>(
    context: context,
    isScrollControlled: true,
    useSafeArea: true,
    builder: (ctx) => DraggableScrollableSheet(
      expand: false,
      initialChildSize: 0.7,
      maxChildSize: 0.95,
      builder: (ctx, scroll) => ListView(controller: scroll, padding: const EdgeInsets.fromLTRB(20, 0, 20, 32), children: [
        Text('Status', style: Theme.of(ctx).textTheme.titleLarge),
        const SizedBox(height: AppSpacing.s4),
        _SheetGroup('Automation', [
          _StatusRow('Automatic publishing', null,
              text: automation['auto_publish_enabled'] == true ? 'On (${automation['mode']})' : 'Off'),
          _StatusRow('Publishing', automation['publishing_paused'] == true ? 'paused' : 'healthy'),
          _StatusRow('Job submissions', (d['jobs_controls'] as Map)['submissions_paused'] == true ? 'paused' : 'healthy'),
          _StatusRow('Job discovery', (d['jobs_controls'] as Map)['discovery_paused'] == true ? 'paused' : 'healthy'),
        ]),
        _SheetGroup('Publishing issues', [
          if (failures.isEmpty) const Text('No recent failures.'),
          for (final f in failures)
            ListTile(contentPadding: EdgeInsets.zero, title: Text('${f['platform']}'), subtitle: Text('${f['error'] ?? ''}'),
                trailing: StatusChip(f['status'] as String?), onTap: () => ctx.push('/published')),
        ]),
        _SheetGroup('Job search', [
          _StatusRow('Last search', (jobs['last_search'] as Map?)?['status'] as String?,
              text: (jobs['last_search'] as Map?)?['at'] == null ? 'never' : _short((jobs['last_search'] as Map)['at'] as String)),
          _StatusRow('Next scheduled', null,
              text: (jobs['next_searches'] as List).isEmpty ? 'paused' : (jobs['next_searches'] as List).map((t) => _short('$t')).join(' · ')),
          _StatusRow('Applications in progress', null, text: '${jobs['applications_in_progress'] ?? 0}'),
          for (final dl in (jobs['deadlines'] as List? ?? []).cast<Map>())
            InkWell(
              onTap: () => ctx.push('/applications/${dl['application_id']}'),
              child: _StatusRow('${dl['ref']} deadline', null, text: _short('${dl['deadline_at']}')),
            ),
          for (final s in (jobs['source_health'] as List).cast<Map>())
            _StatusRow('${s['display_name']}', s['paused'] == true ? 'paused' : s['health'] as String?),
        ]),
        _SheetGroup('Connected accounts', [
          if (accounts.isEmpty) const Text('No accounts connected yet.'),
          for (final a in accounts)
            _StatusRow('${a['platform']} · ${a['display_name']}${a['sandbox'] == true ? ' (sandbox)' : ''}',
                a['status'] == 'enabled' ? a['authorization_status'] as String? : a['status'] as String?),
          Align(alignment: Alignment.centerLeft,
              child: TextButton(onPressed: () => ctx.push('/accounts'), child: const Text('Manage accounts'))),
        ]),
      ]),
    ),
  );
}

class _SheetGroup extends StatelessWidget {
  const _SheetGroup(this.title, this.children);
  final String title;
  final List<Widget> children;
  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Padding(
      padding: const EdgeInsets.only(bottom: AppSpacing.s4),
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Padding(
          padding: const EdgeInsets.only(left: AppSpacing.s1, bottom: AppSpacing.s2),
          child: Text(title.toUpperCase(),
              style: Theme.of(context).textTheme.labelLarge?.copyWith(color: c.textMuted, letterSpacing: 1.1, fontSize: 12)),
        ),
        Container(
          padding: const EdgeInsets.symmetric(horizontal: AppSpacing.s4, vertical: AppSpacing.s2),
          decoration: BoxDecoration(color: c.surfaceMuted, borderRadius: BorderRadius.circular(AppRadius.md)),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: children),
        ),
      ]),
    );
  }
}

class _StatusRow extends StatelessWidget {
  const _StatusRow(this.label, this.status, {this.text});
  final String label;
  final String? status;
  final String? text;
  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 6),
        child: Row(children: [
          Expanded(child: Text(label)),
          if (text != null) Flexible(child: Text(text!, textAlign: TextAlign.end)) else if (status != null) StatusChip(status),
        ]),
      );
}
