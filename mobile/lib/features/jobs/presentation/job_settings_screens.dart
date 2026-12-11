import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_models.g.dart';
import '../../../core/providers.dart';
import '../../../core/status.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/app_bar.dart';
import '../../../core/ui/form_helpers.dart';
import '../../../core/ui/widgets.dart';

final jobPreferencesProvider = FutureProvider.autoDispose<JobPreferencesOut>(
    (ref) async => JobPreferencesOut.fromJson(await ref.read(apiClientProvider).get<Map<String, dynamic>>('/jobs/preferences')));

final assetsProvider = FutureProvider.autoDispose<List<AssetOut>>((ref) async {
  final r = await ref.read(apiClientProvider).get<List<dynamic>>('/assets');
  return r.map((a) => AssetOut.fromJson(Map<String, dynamic>.from(a as Map))).toList();
});

final jobSourcesProvider = FutureProvider.autoDispose<List<JobSourceOut>>((ref) async {
  final r = await ref.read(apiClientProvider).get<List<dynamic>>('/jobs/sources');
  return r.map((s) => JobSourceOut.fromJson(Map<String, dynamic>.from(s as Map))).toList();
});

final searchRunsProvider = FutureProvider.autoDispose<List<SearchRunOut>>((ref) async {
  final r = await ref.read(apiClientProvider).get<List<dynamic>>('/jobs/search-runs', query: {'limit': 20});
  return r.map((s) => SearchRunOut.fromJson(Map<String, dynamic>.from(s as Map))).toList();
});

const _families = ['frontend', 'backend', 'full_stack', 'python', 'javascript', 'ai', 'data', 'qa', 'devops', 'security', 'support',
  'mobile', 'software'];
const _workTypes = ['full_time', 'part_time', 'contract', 'internship'];
const _levels = ['intern', 'junior', 'mid', 'senior', 'lead'];

/// Job preferences (web parity: /jobs/preferences). Hard filters always win over scores.
class JobPreferencesScreen extends ConsumerStatefulWidget {
  const JobPreferencesScreen({super.key});
  @override
  ConsumerState<JobPreferencesScreen> createState() => _JobPreferencesScreenState();
}

class _JobPreferencesScreenState extends ConsumerState<JobPreferencesScreen> {
  final _include = TextEditingController();
  final _exclude = TextEditingController();
  final _blocked = TextEditingController();
  final _country = TextEditingController();
  final _salary = TextEditingController();
  final _currency = TextEditingController();
  final _timezone = TextEditingController();
  final _runTimes = TextEditingController();
  bool _schedule = true;
  List<String> _roleFamilies = [];
  List<String> _work = [];
  List<String> _seniority = [];
  bool _loaded = false;

  void _load(JobPreferencesOut p) {
    if (_loaded) return;
    _loaded = true;
    _include.text = csvJoin(p.includeTerms);
    _exclude.text = csvJoin(p.excludeTerms);
    _blocked.text = csvJoin(p.blockedEmployers);
    _country.text = p.userCountry ?? '';
    _salary.text = p.salaryFloor?.toString() ?? '';
    _currency.text = p.salaryCurrency ?? '';
    _timezone.text = p.timezone;
    _runTimes.text = csvJoin(p.runTimes);
    _schedule = p.scheduleEnabled;
    _roleFamilies = p.roleFamilies.cast<String>();
    _work = p.workTypes.cast<String>();
    _seniority = p.seniority.cast<String>();
  }

  Future<void> _refresh() async => ref.invalidate(jobPreferencesProvider);

  Future<void> _save() => runAction(context, () async {
        await ref.read(apiClientProvider).put<Map<String, dynamic>>('/jobs/preferences', data: {
          'include_terms': csvSplit(_include.text),
          'exclude_terms': csvSplit(_exclude.text),
          'blocked_employers': csvSplit(_blocked.text),
          'user_country': _country.text.trim().isEmpty ? null : _country.text.trim(),
          'timezone': _timezone.text.trim(),
          'salary_floor': double.tryParse(_salary.text.trim()),
          'salary_currency': _currency.text.trim().isEmpty ? null : _currency.text.trim().toUpperCase(),
          'run_times': csvSplit(_runTimes.text),
          'schedule_enabled': _schedule,
          'role_families': _roleFamilies,
          'work_types': _work,
          'seniority': _seniority,
        });
        await _refresh();
      }, ok: 'Preferences saved and jobs re-scored.');

  Future<void> _uploadCv() async {
    final file = await pickUpload(['pdf', 'docx', 'txt', 'md']);
    if (file == null || !mounted) return;
    final api = ref.read(apiClientProvider);
    await runAction(context, () async {
      await api.post<Map<String, dynamic>>('/assets', data: FormData.fromMap({'file': file}));
      ref.invalidate(assetsProvider);
      await api.post<Map<String, dynamic>>('/jobs/preferences/refresh-skills');
      await _refresh();
    }, ok: 'CV uploaded (encrypted). Skills refreshed.');
  }

  @override
  Widget build(BuildContext context) {
    final api = ref.read(apiClientProvider);
    return Scaffold(
      appBar: RpAppBar(title: const Text('Job preferences')),
      body: AsyncBody(
        value: ref.watch(jobPreferencesProvider),
        onRetry: _refresh,
        builder: (p) {
          _load(p);
          return ListView(padding: const EdgeInsets.all(AppSpacing.s4), children: [
            Text('Hard filters always win over scores. Feedback never changes these rules silently.',
                style: Theme.of(context).textTheme.bodySmall),
            const SizedBox(height: AppSpacing.s3),
            SectionCard(
              title: "What you're looking for",
              child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                TextField(controller: _include, decoration: const InputDecoration(labelText: 'Include terms', helperText: 'Comma-separated, e.g. React, Python')),
                TextField(controller: _exclude, decoration: const InputDecoration(labelText: 'Exclude terms (hard filter)', helperText: 'e.g. unpaid, commission only')),
                TextField(controller: _blocked, decoration: const InputDecoration(labelText: 'Blocked employers')),
                TextField(controller: _country, decoration: const InputDecoration(labelText: 'Your country', helperText: 'Used to check location eligibility, e.g. Nigeria')),
                Row(children: [
                  Expanded(child: TextField(controller: _salary, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'Salary floor'))),
                  const SizedBox(width: AppSpacing.s3),
                  Expanded(child: TextField(controller: _currency, maxLength: 3, decoration: const InputDecoration(labelText: 'Currency', helperText: 'ISO code, e.g. USD'))),
                ]),
                const SizedBox(height: AppSpacing.s3),
                MultiChips(label: 'Role families', options: _families, selected: _roleFamilies, onChanged: (v) => setState(() => _roleFamilies = v)),
                const SizedBox(height: AppSpacing.s3),
                MultiChips(label: 'Work types', options: _workTypes, selected: _work, onChanged: (v) => setState(() => _work = v)),
                const SizedBox(height: AppSpacing.s3),
                MultiChips(label: 'Seniority', options: _levels, selected: _seniority, onChanged: (v) => setState(() => _seniority = v)),
              ]),
            ),
            const SizedBox(height: AppSpacing.s4),
            SectionCard(
              title: 'Schedule',
              child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                TextField(controller: _timezone, decoration: const InputDecoration(labelText: 'Timezone')),
                TextField(controller: _runTimes, decoration: const InputDecoration(labelText: 'Run times (local)', helperText: 'Twice daily by default, e.g. 08:00, 18:00')),
                SwitchListTile(contentPadding: EdgeInsets.zero, title: const Text('Run scheduled searches'), value: _schedule,
                    onChanged: (v) => setState(() => _schedule = v)),
                Text('Next runs: ${(p.nextRuns ?? []).map(fmtDate).join(' · ').isEmpty ? 'paused' : (p.nextRuns ?? []).map(fmtDate).join(' · ')}',
                    style: Theme.of(context).textTheme.bodySmall),
                Wrap(spacing: 8, children: [
                  OutlinedButton(
                    onPressed: () => runAction(context, () async {
                      await api.post<Map<String, dynamic>>('/jobs/pause', data: {'scope': 'discovery', 'paused': !p.discoveryPaused});
                      await _refresh();
                    }, ok: 'Updated.'),
                    child: Text(p.discoveryPaused ? 'Resume discovery' : 'Pause discovery'),
                  ),
                  OutlinedButton(
                    onPressed: () => runAction(context, () async {
                      await api.post<Map<String, dynamic>>('/jobs/pause', data: {'scope': 'submissions', 'paused': !p.submissionsPaused});
                      await _refresh();
                    }, ok: 'Updated.'),
                    child: Text(p.submissionsPaused ? 'Resume submissions' : 'Pause submissions'),
                  ),
                ]),
              ]),
            ),
            const SizedBox(height: AppSpacing.s3),
            FilledButton(onPressed: _save, child: const Text('Save preferences')),
            const SizedBox(height: AppSpacing.s4),
            SectionCard(
              title: 'Skills used for matching',
              trailing: TextButton(
                onPressed: () => runAction(context, () async {
                  await api.post<Map<String, dynamic>>('/jobs/preferences/refresh-skills');
                  await _refresh();
                }, ok: 'Skills refreshed from your approved profile and CV.'),
                child: const Text('Refresh'),
              ),
              child: Wrap(spacing: 6, runSpacing: 6, children: [
                for (final s in p.jobSkills.cast<Map>())
                  ToneChip(
                    tone: s['source'] == 'interest' ? Tone.neutral : Tone.info,
                    icon: s['source'] == 'interest' ? Icons.circle_outlined : Icons.check,
                    label: '${s['skill']} · ${s['source'] == 'interest' ? 'interest (not matched)' : s['source']}',
                  ),
              ]),
            ),
            const SizedBox(height: AppSpacing.s4),
            SectionCard(
              title: 'Your CVs',
              child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                OutlinedButton.icon(onPressed: _uploadCv, icon: const Icon(Icons.upload_file),
                    label: const Text('Upload CV (.pdf, .docx, .txt, .md — max 5 MB)')),
                ref.watch(assetsProvider).when(
                      loading: () => const LinearProgressIndicator(),
                      error: (e, _) => Text(errorText(e)),
                      data: (assets) => Column(children: [
                        for (final a in assets)
                          ListTile(
                            contentPadding: EdgeInsets.zero,
                            title: Text('${a.filename}${a.isDefaultResume ? ' (default)' : ''}'),
                            trailing: TextButton(
                              onPressed: () async {
                                if (!await confirmSheet(context, title: 'Delete this CV?',
                                    body: 'The file is deleted and its download links stop working.', confirmLabel: 'Delete', destructive: true)) {
                                  return;
                                }
                                if (!context.mounted) return;
                                await runAction(context, () async {
                                  await api.delete<Map<String, dynamic>>('/assets/${a.id}', query: {'confirm': true});
                                  ref.invalidate(assetsProvider);
                                }, ok: 'Deleted. Download links stopped working.');
                              },
                              child: const Text('Delete'),
                            ),
                          ),
                      ]),
                    ),
              ]),
            ),
          ]);
        },
      ),
    );
  }
}

/// Job sources (web parity: /jobs/sources): terms review, enable/pause, manual listings, recent runs.
class JobSourcesScreen extends ConsumerStatefulWidget {
  const JobSourcesScreen({super.key});
  @override
  ConsumerState<JobSourcesScreen> createState() => _JobSourcesScreenState();
}

class _JobSourcesScreenState extends ConsumerState<JobSourcesScreen> {
  final Map<String, TextEditingController> _notes = {};
  final _url = TextEditingController();
  final _text = TextEditingController();

  Future<void> _act(Future<void> Function() fn, String ok) => runAction(context, () async {
        await fn();
        ref.invalidate(jobSourcesProvider);
      }, ok: ok);

  @override
  Widget build(BuildContext context) {
    final api = ref.read(apiClientProvider);
    return Scaffold(
      appBar: RpAppBar(title: const Text('Job sources')),
      body: AsyncBody(
        value: ref.watch(jobSourcesProvider),
        onRetry: () => ref.invalidate(jobSourcesProvider),
        builder: (sources) => ListView(padding: const EdgeInsets.all(AppSpacing.s4), children: [
          Text('Each source declares exactly what it can do. Sources stay disabled until their terms and authorization are '
              'reviewed; unsupported capabilities are never simulated.', style: Theme.of(context).textTheme.bodySmall),
          const SizedBox(height: AppSpacing.s3),
          for (final s in sources) ...[
            SectionCard(
              title: s.displayName,
              trailing: StatusChip(s.paused ? 'paused' : s.enabled ? s.healthStatus : 'skipped'),
              child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                Align(
                  alignment: Alignment.centerLeft,
                  child: ToneChip(
                    tone: switch (s.termsReviewStatus) { 'approved' => Tone.success, 'rejected' => Tone.danger, _ => Tone.warning },
                    label: 'Terms: ${s.termsReviewStatus}',
                  ),
                ),
                const SizedBox(height: 6),
                Text('Capabilities: ${s.capabilitiesJson.entries.map((e) => '${humanize(e.key)} ${e.value == true ? '✓' : '✗'}').join(' · ')}'),
                Text('Rate policy: ${s.rateLimitPolicy} · last success ${fmtDate(s.lastSuccessAt)}'
                    '${s.lastErrorCode != null ? ' · last error ${s.lastErrorCode}' : ''}', style: Theme.of(context).textTheme.bodySmall),
                if (s.termsUrl != null)
                  Align(alignment: Alignment.centerLeft,
                      child: TextButton(onPressed: () => openLink(context, s.termsUrl!), child: const Text('Terms / documentation'))),
                if (s.termsReviewNotes != null) Text('Review notes: ${s.termsReviewNotes}', style: Theme.of(context).textTheme.bodySmall),
                if (s.termsReviewStatus != 'approved') ...[
                  TextField(
                    controller: _notes.putIfAbsent(s.id, TextEditingController.new),
                    maxLines: 2,
                    onChanged: (_) => setState(() {}),
                    decoration: const InputDecoration(labelText: 'Terms review notes',
                        helperText: 'What you checked: API terms, quotas, attribution, regions'),
                  ),
                  OutlinedButton(
                    onPressed: (_notes[s.id]?.text.length ?? 0) < 10
                        ? null
                        : () => _act(() => api.post<Map<String, dynamic>>('/jobs/sources/${s.id}/terms-review',
                            data: {'status': 'approved', 'notes': _notes[s.id]!.text}), 'Review recorded.'),
                    child: const Text('Record approval'),
                  ),
                ],
                Wrap(spacing: 8, children: [
                  if (s.termsReviewStatus == 'approved')
                    OutlinedButton(
                      onPressed: () => _act(() => api.post<Map<String, dynamic>>('/jobs/sources/${s.id}/enable', data: {'enabled': !s.enabled}),
                          s.enabled ? 'Disabled.' : 'Enabled.'),
                      child: Text(s.enabled ? 'Disable' : 'Enable'),
                    ),
                  if (s.enabled)
                    TextButton(
                      onPressed: () => _act(() => api.post<Map<String, dynamic>>('/jobs/sources/${s.id}/pause', data: {'paused': !s.paused}),
                          s.paused ? 'Resumed.' : 'Paused.'),
                      child: Text(s.paused ? 'Resume' : 'Pause'),
                    ),
                ]),
              ]),
            ),
            const SizedBox(height: AppSpacing.s3),
          ],
          SectionCard(
            title: 'Add a listing manually',
            child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              Text('For sources without authorized access (e.g. LinkedIn or X job posts), paste the URL and optionally the text.',
                  style: Theme.of(context).textTheme.bodySmall),
              TextField(controller: _url, keyboardType: TextInputType.url, onChanged: (_) => setState(() {}),
                  decoration: const InputDecoration(labelText: 'Listing URL')),
              TextField(controller: _text, maxLines: 4, decoration: const InputDecoration(labelText: 'Listing text (optional)')),
              const SizedBox(height: AppSpacing.s2),
              OutlinedButton(
                onPressed: _url.text.trim().isEmpty
                    ? null
                    : () => _act(() async {
                          await api.post<Map<String, dynamic>>('/jobs/manual',
                              data: {'url': _url.text.trim(), 'text': _text.text.trim().isEmpty ? null : _text.text.trim()});
                          _url.clear();
                          _text.clear();
                        }, 'Listing added as unverified.'),
                child: const Text('Add listing'),
              ),
            ]),
          ),
          const SizedBox(height: AppSpacing.s4),
          SectionCard(
            title: 'Recent runs',
            child: ref.watch(searchRunsProvider).when(
                  loading: () => const LinearProgressIndicator(),
                  error: (e, _) => Text(errorText(e)),
                  data: (runs) => Column(children: [
                    if (runs.isEmpty) const Text('No runs yet.'),
                    for (final r in runs)
                      ListTile(
                        contentPadding: EdgeInsets.zero,
                        title: Text('${r.triggerType} · ${fmtDate(r.createdAt)} · ${r.resultCount} results (${r.newCount} new)'),
                        subtitle: r.errorSummary != null ? Text(r.errorSummary!) : null,
                        trailing: StatusChip(r.status),
                      ),
                  ]),
                ),
          ),
        ]),
      ),
    );
  }
}
