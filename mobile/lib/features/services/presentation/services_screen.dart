import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/providers.dart';
import '../../../core/status.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/app_bar.dart';
import '../../../core/ui/widgets.dart';

/// Mobile twin of the web "API & Services" page: which outside services RolePilot uses, whether
/// each is working, which AI is answering, and recent activity. Keys are never sent to the app.
final servicesProvider = FutureProvider.autoDispose<Map<String, dynamic>>(
    (ref) => ref.read(apiClientProvider).get<Map<String, dynamic>>('/system/services'));

final activityProvider = FutureProvider.autoDispose.family<List<Map<String, dynamic>>, String>((ref, kind) async {
  final res = await ref.read(apiClientProvider).get<Map<String, dynamic>>('/system/activity', query: {'kind': kind, 'limit': 50});
  return (res['items'] as List).map((i) => Map<String, dynamic>.from(i as Map)).toList();
});

const _filters = [('all', 'Everything'), ('ai', 'AI calls'), ('events', 'Events')];

String ago(String? iso, {DateTime? now}) {
  final d = iso == null ? null : DateTime.tryParse(iso);
  if (d == null) return '—';
  final s = (now ?? DateTime.now()).toUtc().difference(d.toUtc()).inSeconds;
  if (s < 60) return 'just now';
  if (s < 3600) return '${s ~/ 60} min ago';
  if (s < 86400) return '${s ~/ 3600} h ago';
  return '${s ~/ 86400} d ago';
}

List<Map<String, dynamic>> _rows(Object? list) => (list as List).map((r) => Map<String, dynamic>.from(r as Map)).toList();

class ServicesScreen extends ConsumerStatefulWidget {
  const ServicesScreen({super.key});
  @override
  ConsumerState<ServicesScreen> createState() => _ServicesScreenState();
}

class _ServicesScreenState extends ConsumerState<ServicesScreen> {
  bool _checking = false;
  String _filter = 'all';

  Future<void> _runCheck() async {
    setState(() => _checking = true);
    try {
      await ref.read(apiClientProvider).post<Map<String, dynamic>>('/system/services/check');
      ref.invalidate(servicesProvider);
      ref.invalidate(activityProvider);
      if (mounted) showMessage(context, 'Health check finished.');
    } catch (e) {
      if (mounted) showMessage(context, errorText(e));
    } finally {
      if (mounted) setState(() => _checking = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: RpAppBar(title: const Text('API & Services')),
      body: AsyncBody(
        value: ref.watch(servicesProvider),
        onRetry: () => ref.invalidate(servicesProvider),
        builder: (d) {
          final ai = Map<String, dynamic>.from(d['ai'] as Map);
          final providers = _rows(ai['providers']);
          final groups = <(String, List<Map<String, dynamic>>)>[
            ('Research sources', _rows(d['research'])),
            ('Social publishing', _rows(d['social'])),
            ('Job sources', _rows(d['jobs'])),
            ('Notifications', _rows(d['notifications'])),
            ('App infrastructure', _rows(d['infrastructure'])),
          ];
          final attention = [...providers, for (final g in groups) ...g.$2]
              .where((r) => const {'failing', 'revoked', 'expired'}.contains(r['status']))
              .length;
          final answering = (ai['last_answered_by'] ?? ai['first_ready']) as String;
          final sandbox = (d['mode'] as Map)['integrations'] == 'sandbox';

          return RefreshIndicator(
            onRefresh: () async {
              ref.invalidate(servicesProvider);
              ref.invalidate(activityProvider);
            },
            child: ListView(padding: const EdgeInsets.all(AppSpacing.s4), children: [
              Text(
                '${d['last_checked_at'] == null ? 'No health check run yet.' : 'Last health check ${ago(d['last_checked_at'] as String?)}.'}'
                ' The check uses free, read-only requests and does not use up your AI quota.'
                '${sandbox ? ' Social platforms are in simulator mode.' : ''} Keys are never shown here.',
                style: TextStyle(color: context.colors.textMuted),
              ),
              const SizedBox(height: AppSpacing.s3),
              FilledButton.icon(
                onPressed: _checking ? null : _runCheck,
                icon: _checking
                    ? const SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2))
                    : const Icon(Icons.refresh),
                label: const Text('Run health check'),
              ),
              const SizedBox(height: AppSpacing.s4),
              SectionCard(
                title: 'Summary',
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  _fact('AI answering now', answering,
                      ai['last_answered_at'] == null ? 'No AI calls in the last 24 hours' : 'Last answer ${ago(ai['last_answered_at'] as String?)}'),
                  _fact('Main AI (first choice)', ai['configured_main'] as String, null),
                  _fact('AI calls, last 24 hours', '${ai['calls_24h']}', '${ai['failures_24h']} failed and moved to a backup'),
                  _fact('Services needing attention', '$attention', attention == 0 ? 'All clear' : 'See the red badges below'),
                ]),
              ),
              const SizedBox(height: AppSpacing.s3),
              SectionCard(
                title: 'AI providers',
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text('Tried from top to bottom. When one fails or runs out of free quota, the next one answers automatically.',
                      style: TextStyle(color: context.colors.textMuted)),
                  for (final p in providers) _AiTile(p, answering: p['name'] == answering),
                ]),
              ),
              for (final (title, rows) in groups) ...[
                const SizedBox(height: AppSpacing.s3),
                SectionCard(
                  title: title,
                  child: rows.isEmpty
                      ? const Text('Nothing registered yet.')
                      : Column(children: [for (final r in rows) _ServiceTile(r)]),
                ),
              ],
              const SizedBox(height: AppSpacing.s3),
              SectionCard(
                title: 'Activity log',
                child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                  SegmentedButton<String>(
                    segments: [for (final (k, l) in _filters) ButtonSegment(value: k, label: Text(l))],
                    selected: {_filter},
                    showSelectedIcon: false,
                    onSelectionChanged: (s) => setState(() => _filter = s.first),
                  ),
                  const SizedBox(height: AppSpacing.s2),
                  ref.watch(activityProvider(_filter)).when(
                        loading: () => const Padding(padding: EdgeInsets.all(16), child: LinearProgressIndicator()),
                        error: (e, _) => Text(errorText(e)),
                        data: (items) => items.isEmpty
                            ? const Padding(padding: EdgeInsets.all(8), child: Text('Nothing recorded yet.'))
                            : Column(children: [for (final i in items) _ActivityTile(i)]),
                      ),
                ]),
              ),
            ]),
          );
        },
      ),
    );
  }

  Widget _fact(String label, String value, String? hint) => Padding(
        padding: const EdgeInsets.only(bottom: AppSpacing.s3),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(label, style: TextStyle(color: context.colors.textMuted, fontSize: AppFontSize.sm)),
          Text(value, style: Theme.of(context).textTheme.titleMedium),
          if (hint != null) Text(hint, style: TextStyle(color: context.colors.textMuted, fontSize: AppFontSize.xs)),
        ]),
      );
}

class _AiTile extends StatelessWidget {
  const _AiTile(this.p, {required this.answering});
  final Map<String, dynamic> p;
  final bool answering;

  @override
  Widget build(BuildContext context) {
    final latency = p['avg_latency_ms'] as int?;
    final calls = p['calls_24h'] as int;
    final failures = p['failures_24h'] as int;
    final role = p['role'] as String;
    return ListTile(
      contentPadding: EdgeInsets.zero,
      title: Wrap(spacing: 6, runSpacing: 4, crossAxisAlignment: WrapCrossAlignment.center, children: [
        Text(p['name'] as String, style: const TextStyle(fontWeight: FontWeight.w600)),
        if (answering) const ToneChip(tone: Tone.info, label: 'Answering now', icon: Icons.check),
      ]),
      subtitle: Text([
        '${role[0].toUpperCase()}${role.substring(1)}${p['model'] != null ? ' · ${p['model']}' : ''}',
        p['detail'] as String,
        '$calls call${calls == 1 ? '' : 's'} in 24 h${failures > 0 ? ' ($failures failed)' : ''}'
            '${latency != null ? ' · ${(latency / 1000).toStringAsFixed(1)} s avg' : ''}'
            '${p['last_used_at'] != null ? ' · last used ${ago(p['last_used_at'] as String?)}' : ''}',
      ].join('\n')),
      isThreeLine: true,
      trailing: StatusChip(p['status'] as String?),
    );
  }
}

class _ServiceTile extends StatelessWidget {
  const _ServiceTile(this.r);
  final Map<String, dynamic> r;

  @override
  Widget build(BuildContext context) {
    final lines = <String>[
      if (r['detail'] != null) r['detail'] as String,
      if (r['terms_review'] != null) 'Terms review: ${(r['terms_review'] as String).replaceAll('_', ' ')}',
      if (r['last_success_at'] != null) 'Last success ${ago(r['last_success_at'] as String?)}',
      if (r['last_error'] != null) 'Last error: ${r['last_error']}',
      if (r['accounts'] is List && (r['accounts'] as List).isNotEmpty)
        'Accounts: ${(r['accounts'] as List).map((a) => '${(a as Map)['display_name']}${a['sandbox'] == true ? ' (simulator)' : ''}').join(', ')}',
    ];
    return ListTile(
      contentPadding: EdgeInsets.zero,
      title: Wrap(spacing: 6, runSpacing: 4, crossAxisAlignment: WrapCrossAlignment.center, children: [
        Text(r['name'] as String, style: const TextStyle(fontWeight: FontWeight.w600)),
        if (r['sample_data'] == true && r['active'] == true)
          const ToneChip(tone: Tone.warning, label: 'Sample data', icon: Icons.warning_amber),
      ]),
      subtitle: lines.isEmpty ? null : Text(lines.join('\n')),
      trailing: StatusChip(r['status'] as String?),
    );
  }
}

class _ActivityTile extends StatelessWidget {
  const _ActivityTile(this.i);
  final Map<String, dynamic> i;

  @override
  Widget build(BuildContext context) {
    String cap(String s) => s.isEmpty ? s : '${s[0].toUpperCase()}${s.substring(1)}';
    return ListTile(
      contentPadding: EdgeInsets.zero,
      dense: true,
      leading: Icon(i['kind'] == 'ai' ? Icons.smart_toy_outlined : Icons.history, size: 20),
      title: Text('${cap(i['service'] as String)} · ${i['action']}'),
      subtitle: Text('${ago(i['at'] as String?)} · ${i['detail']}'),
      trailing: i['status'] == null ? null : StatusChip(i['status'] as String?),
    );
  }
}
