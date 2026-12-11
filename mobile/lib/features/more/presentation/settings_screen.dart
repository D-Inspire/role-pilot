import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/network/api_models.g.dart';
import '../../../core/providers.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/app_bar.dart';
import '../../../core/ui/emergency_pause.dart';
import '../../../core/ui/form_helpers.dart';
import '../../../core/ui/widgets.dart';
import 'more_screens.dart';

final jobPrefsProvider = FutureProvider.autoDispose<JobPreferencesOut>(
    (ref) async => JobPreferencesOut.fromJson(await ref.read(apiClientProvider).get<Map<String, dynamic>>('/jobs/preferences')));

final settingsProvider = FutureProvider.autoDispose<UserOut>(
    (ref) async => UserOut.fromJson(await ref.read(apiClientProvider).get<Map<String, dynamic>>('/settings')));

final factsProvider = FutureProvider.autoDispose<List<FactOut>>((ref) async {
  final r = await ref.read(apiClientProvider).get<List<dynamic>>('/profile/facts');
  return r.map((f) => FactOut.fromJson(Map<String, dynamic>.from(f as Map))).toList();
});

final privacySummaryProvider = FutureProvider.autoDispose<Map<String, dynamic>>(
    (ref) => ref.read(apiClientProvider).get<Map<String, dynamic>>('/privacy/summary'));

const _days = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday'];
const _categories = ['contact_info', 'financial', 'government_id', 'health', 'relationships'];
const _factKeys = ['full_name', 'email', 'phone', 'location', 'portfolio_url', 'github_url', 'linkedin_url', 'current_title',
  'years_experience', 'work_authorization', 'sponsorship_needed', 'salary_expectation', 'notice_period'];

/// Settings & Privacy (web parity: /settings).
class SettingsScreen extends ConsumerWidget {
  const SettingsScreen({super.key});
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final mode = ref.watch(themeModeProvider);
    final api = ref.read(apiClientProvider);
    Future<void> pauseScope(String scope, bool paused) async {
      if (!await ref.read(biometricGateProvider).confirm(paused ? 'Pause $scope' : 'Resume $scope')) return;
      if (!context.mounted) return;
      await runAction(context, () async {
        await api.post<Map<String, dynamic>>('/jobs/pause', data: {'scope': scope, 'paused': paused});
        ref.invalidate(jobPrefsProvider);
      });
    }

    return Scaffold(
      appBar: RpAppBar(title: const Text('Settings & Privacy')),
      body: AsyncBody(
        value: ref.watch(settingsProvider),
        onRetry: () => ref.invalidate(settingsProvider),
        builder: (user) => ListView(padding: const EdgeInsets.all(AppSpacing.s4), children: [
          const EmergencyPauseButton(),
          const SizedBox(height: AppSpacing.s4),
          SectionCard(
            title: 'Account',
            child: Column(children: [
              ListTile(contentPadding: EdgeInsets.zero, leading: const Icon(Icons.person_outline), title: Text(user.displayName),
                  subtitle: Text(user.email)),
              ListTile(
                contentPadding: EdgeInsets.zero,
                leading: const Icon(Icons.lock_outline),
                title: const Text('Change password'),
                trailing: const Icon(Icons.chevron_right),
                onTap: () => context.push('/change-password'),
              ),
            ]),
          ),
          const SizedBox(height: AppSpacing.s4),
          _ProfileSettings(user: user),
          const SizedBox(height: AppSpacing.s4),
          const _PolicySettings(),
          const SizedBox(height: AppSpacing.s4),
          _IntegrationAndNotifications(user: user),
          const SizedBox(height: AppSpacing.s4),
          SectionCard(
            title: 'Job search',
            child: ref.watch(jobPrefsProvider).when(
                  loading: () => const LinearProgressIndicator(),
                  error: (e, _) => Text(errorText(e)),
                  data: (p) => Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text('Schedule: ${p.runTimes.join(', ')} (${p.timezone})'),
                    Text('Next: ${(p.nextRuns ?? []).map(fmtDate).join(' · ')}'),
                    SwitchListTile(contentPadding: EdgeInsets.zero, title: const Text('Discovery paused'), value: p.discoveryPaused,
                        onChanged: (v) => pauseScope('discovery', v)),
                    SwitchListTile(contentPadding: EdgeInsets.zero, title: const Text('Submissions paused'), value: p.submissionsPaused,
                        onChanged: (v) => pauseScope('submissions', v)),
                    TextButton(onPressed: () => context.push('/jobs-preferences'), child: const Text('All job preferences')),
                  ]),
                ),
          ),
          const SizedBox(height: AppSpacing.s4),
          const _Facts(),
          const SizedBox(height: AppSpacing.s4),
          _Privacy(user: user),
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
          OutlinedButton.icon(onPressed: () => confirmSignOut(context, ref), icon: const Icon(Icons.logout), label: const Text('Sign out')),
        ]),
      ),
    );
  }
}

class _ProfileSettings extends ConsumerStatefulWidget {
  const _ProfileSettings({required this.user});
  final UserOut user;
  @override
  ConsumerState<_ProfileSettings> createState() => _ProfileSettingsState();
}

class _ProfileSettingsState extends ConsumerState<_ProfileSettings> {
  late final _name = TextEditingController(text: widget.user.displayName);
  late final _tz = TextEditingController(text: widget.user.timezone);
  late final _desc = TextEditingController(text: widget.user.professionalDescription ?? '');
  late final _audience = TextEditingController(text: widget.user.targetAudience ?? '');
  late final _perWeek = TextEditingController(text: '${widget.user.postingFrequencyPerWeek}');
  late String _tone = widget.user.preferredTone;
  late String _reading = widget.user.readingLevel;
  late String _length = widget.user.defaultLength;
  late final Map _window = widget.user.publishingWindows.isNotEmpty ? widget.user.publishingWindows.first as Map : const {};
  late final _start = TextEditingController(text: '${_window['start'] ?? ''}');
  late final _end = TextEditingController(text: '${_window['end'] ?? ''}');
  late List<String> _excludedDays = widget.user.excludedDays.cast<String>();

  @override
  Widget build(BuildContext context) => SectionCard(
        title: 'Profile and writing',
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          TextField(controller: _name, decoration: const InputDecoration(labelText: 'Display name')),
          TextField(controller: _tz, decoration: const InputDecoration(labelText: 'Timezone', helperText: 'IANA name, e.g. Africa/Lagos')),
          TextField(controller: _desc, maxLines: 2, decoration: const InputDecoration(labelText: 'Professional description')),
          TextField(controller: _audience, decoration: const InputDecoration(labelText: 'Target audience')),
          const SizedBox(height: AppSpacing.s2),
          LabeledDropdown(label: 'Tone', value: _tone,
              options: {for (final v in ['thoughtful', 'practical', 'conversational', 'authoritative']) v: v},
              onChanged: (v) => setState(() => _tone = v)),
          LabeledDropdown(label: 'Reading level', value: _reading,
              options: {for (final v in ['general', 'professional', 'expert']) v: v}, onChanged: (v) => setState(() => _reading = v)),
          LabeledDropdown(label: 'Default length', value: _length,
              options: {for (final v in ['short', 'medium', 'long']) v: v}, onChanged: (v) => setState(() => _length = v)),
          TextField(controller: _perWeek, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'Posts per week')),
          Row(children: [
            Expanded(child: TextField(controller: _start, decoration: const InputDecoration(labelText: 'Window start', hintText: '09:00'))),
            const SizedBox(width: AppSpacing.s3),
            Expanded(child: TextField(controller: _end, decoration: const InputDecoration(labelText: 'Window end', hintText: '17:00'))),
          ]),
          const SizedBox(height: AppSpacing.s3),
          MultiChips(label: 'Excluded days', options: _days, selected: _excludedDays, onChanged: (v) => setState(() => _excludedDays = v)),
          const SizedBox(height: AppSpacing.s3),
          FilledButton(
            onPressed: () => runAction(context, () async {
              final hasWindow = _start.text.trim().isNotEmpty && _end.text.trim().isNotEmpty;
              await ref.read(apiClientProvider).patch<Map<String, dynamic>>('/settings', data: {
                'display_name': _name.text.trim(),
                'timezone': _tz.text.trim(),
                'professional_description': _desc.text,
                'target_audience': _audience.text,
                'preferred_tone': _tone,
                'reading_level': _reading,
                'default_length': _length,
                'posting_frequency_per_week': int.tryParse(_perWeek.text.trim()) ?? widget.user.postingFrequencyPerWeek,
                'publishing_windows': hasWindow ? [{'start': _start.text.trim(), 'end': _end.text.trim()}] : [],
                'excluded_days': _excludedDays,
              });
              ref.invalidate(settingsProvider);
            }, ok: 'Saved.'),
            child: const Text('Save'),
          ),
        ]),
      );
}

class _PolicySettings extends ConsumerStatefulWidget {
  const _PolicySettings();
  @override
  ConsumerState<_PolicySettings> createState() => _PolicySettingsState();
}

class _PolicySettingsState extends ConsumerState<_PolicySettings> {
  Map<String, dynamic>? _p;

  @override
  Widget build(BuildContext context) {
    final value = ref.watch(policyProvider);
    final onboarded = ref.watch(settingsProvider).valueOrNull?.onboardingState['completed'] == true;
    return SectionCard(
      title: 'Publishing policy',
      child: value.when(
        loading: () => const LinearProgressIndicator(),
        error: (e, _) => Text(errorText(e)),
        data: (data) {
          final p = _p ??= Map<String, dynamic>.from(data);
          List<String> list(String k) => (p[k] as List).cast<String>();
          return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            NoticeBox(
                text: 'Automatic publishing is ${data['auto_publish_enabled'] == true ? 'on' : 'off'}. When on, only drafts that pass '
                    'every check, in the categories and platforms you choose, inside your windows, publish without you. High-risk, '
                    'personal-experience and sensitive posts always need your approval.'),
            if (!onboarded)
              const Padding(
                padding: EdgeInsets.only(top: 8),
                child: Text('Finish onboarding before enabling automatic publishing.'),
              ),
            const SizedBox(height: AppSpacing.s3),
            LabeledDropdown(label: 'Mode', value: '${p['mode']}', options: const {
              'manual': 'Manual — every post needs approval',
              'conditional': 'Conditional — chosen low-risk categories',
              'hybrid': 'Hybrid — routine posts automatic',
            }, onChanged: (v) => setState(() => p['mode'] = v)),
            LabeledDropdown(label: 'Highest risk allowed for automatic posts', value: '${p['max_auto_risk']}',
                options: const {'low': 'Low only', 'medium': 'Low and medium'}, onChanged: (v) => setState(() => p['max_auto_risk'] = v)),
            const SizedBox(height: AppSpacing.s3),
            MultiChips(label: 'Platforms for automatic posts', options: const ['linkedin', 'facebook', 'x'], selected: list('auto_platforms'),
                onChanged: (v) => setState(() => p['auto_platforms'] = v)),
            const SizedBox(height: AppSpacing.s3),
            MultiChips(label: 'Categories for automatic posts', options: const ['tutorial', 'explainer', 'analysis', 'discussion'],
                selected: list('auto_categories'), onChanged: (v) => setState(() => p['auto_categories'] = v)),
            SwitchListTile(contentPadding: EdgeInsets.zero, title: const Text('Enable automatic publishing'),
                value: p['auto_publish_enabled'] == true, onChanged: (v) => setState(() => p['auto_publish_enabled'] = v)),
            FilledButton(
              onPressed: () => runAction(context, () async {
                await ref.read(apiClientProvider).put<Map<String, dynamic>>('/publishing/policy', data: {
                  'mode': p['mode'], 'auto_publish_enabled': p['auto_publish_enabled'], 'auto_platforms': p['auto_platforms'],
                  'auto_categories': p['auto_categories'], 'max_auto_risk': p['max_auto_risk'],
                });
                _p = null;
                ref.invalidate(policyProvider);
                ref.invalidate(dashboardProvider);
              }, ok: 'Policy saved. Earlier automatic approvals were re-evaluated.'),
              child: const Text('Save policy'),
            ),
          ]);
        },
      ),
    );
  }
}

class _IntegrationAndNotifications extends ConsumerWidget {
  const _IntegrationAndNotifications({required this.user});
  final UserOut user;
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final integ = user.integrationSettings;
    final prefs = user.notificationPreferences;
    Future<void> patch(Map<String, dynamic> data) => runAction(context, () async {
          await ref.read(apiClientProvider).patch<Map<String, dynamic>>('/settings', data: data);
          ref.invalidate(settingsProvider);
        });
    return SectionCard(
      title: 'Integrations and notifications',
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        for (final pl in ['linkedin', 'facebook', 'x']) ...[
          Text(pl, style: const TextStyle(fontWeight: FontWeight.w600)),
          Row(children: [
            Expanded(
              child: CheckboxListTile(
                contentPadding: EdgeInsets.zero,
                title: const Text('Enabled'),
                value: (integ[pl] as Map?)?['enabled'] != false,
                onChanged: (v) => patch({'integration_settings': {pl: {'enabled': v ?? false}}}),
              ),
            ),
            Expanded(
              child: CheckboxListTile(
                contentPadding: EdgeInsets.zero,
                title: const Text('Paused'),
                value: (integ[pl] as Map?)?['paused'] == true,
                onChanged: (v) => patch({'integration_settings': {pl: {'paused': v ?? false}}}),
              ),
            ),
          ]),
        ],
        const Divider(),
        SwitchListTile(
          contentPadding: EdgeInsets.zero,
          title: const Text('Push notifications (mobile)'),
          value: prefs['push_enabled'] != false,
          onChanged: (v) => patch({'notification_preferences': {...prefs, 'push_enabled': v}}),
        ),
        SwitchListTile(
          contentPadding: EdgeInsets.zero,
          title: const Text('Email for warnings'),
          value: prefs['email_enabled'] == true,
          onChanged: (v) => patch({'notification_preferences': {...prefs, 'email_enabled': v}}),
        ),
      ]),
    );
  }
}

class _Facts extends ConsumerStatefulWidget {
  const _Facts();
  @override
  ConsumerState<_Facts> createState() => _FactsState();
}

class _FactsState extends ConsumerState<_Facts> {
  String _key = _factKeys.first;
  final _value = TextEditingController();

  @override
  Widget build(BuildContext context) {
    final api = ref.read(apiClientProvider);
    return SectionCard(
      title: 'Verified application facts',
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Text('Facts you provide are the only personal details RolePilot puts in applications. Stored encrypted. Sensitive answers '
            '(work authorization, sponsorship, salary) are still shown for review before any submission.',
            style: Theme.of(context).textTheme.bodySmall),
        ref.watch(factsProvider).when(
              loading: () => const LinearProgressIndicator(),
              error: (e, _) => Text(errorText(e)),
              data: (facts) => Column(children: [
                for (final f in facts)
                  ListTile(
                    contentPadding: EdgeInsets.zero,
                    title: Text(f.label),
                    subtitle: Text(f.value),
                    trailing: TextButton(
                      onPressed: () => runAction(context, () async {
                        await api.delete<Map<String, dynamic>>('/profile/facts/${f.factKey}');
                        ref.invalidate(factsProvider);
                      }, ok: 'Removed.'),
                      child: const Text('Remove'),
                    ),
                  ),
              ]),
            ),
        LabeledDropdown(label: 'Fact', value: _key, options: {for (final k in _factKeys) k: humanize(k)},
            onChanged: (v) => setState(() => _key = v)),
        TextField(controller: _value, onChanged: (_) => setState(() {}), decoration: const InputDecoration(labelText: 'Value')),
        const SizedBox(height: AppSpacing.s2),
        OutlinedButton(
          onPressed: _value.text.trim().isEmpty
              ? null
              : () => runAction(context, () async {
                    await api.put<Map<String, dynamic>>('/profile/facts', data: {'fact_key': _key, 'value': _value.text.trim()});
                    _value.clear();
                    ref.invalidate(factsProvider);
                  }, ok: 'Saved.'),
          child: const Text('Save fact'),
        ),
      ]),
    );
  }
}

class _Privacy extends ConsumerStatefulWidget {
  const _Privacy({required this.user});
  final UserOut user;
  @override
  ConsumerState<_Privacy> createState() => _PrivacyState();
}

class _PrivacyState extends ConsumerState<_Privacy> {
  late List<String> _cats = widget.user.excludedCategories.cast<String>();
  late final _keywords = TextEditingController(text: csvJoin(widget.user.excludedKeywords));
  late final _exclusions = TextEditingController(text: csvJoin(widget.user.researchExclusions));

  @override
  Widget build(BuildContext context) {
    final api = ref.read(apiClientProvider);
    final summary = ref.watch(privacySummaryProvider).valueOrNull;
    final providers = (summary?['providers_receiving_data'] as Map?) ?? const {};
    return SectionCard(
      title: 'Privacy',
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        if (summary != null) ...[
          Text('Stored: ${(summary['stored'] as Map).entries.map((e) => '${e.value} ${humanize('${e.key}')}').join(' · ')}'),
          Text('AI: ${providers['ai']} · Embeddings: ${providers['embeddings']}', style: Theme.of(context).textTheme.bodySmall),
          Text('${providers['what_is_sent']}', style: Theme.of(context).textTheme.bodySmall),
          Text('${summary['retention']}', style: Theme.of(context).textTheme.bodySmall),
          const SizedBox(height: AppSpacing.s3),
        ],
        MultiChips(label: 'Exclude these categories from analysis (credentials are always excluded)', options: _categories,
            selected: _cats, onChanged: (v) => setState(() => _cats = v)),
        TextField(controller: _keywords, decoration: const InputDecoration(labelText: 'Exclude messages containing', helperText: 'Comma-separated')),
        TextField(controller: _exclusions, decoration: const InputDecoration(labelText: 'Never research topics about', helperText: 'Comma-separated')),
        const SizedBox(height: AppSpacing.s3),
        FilledButton(
          onPressed: () => runAction(context, () async {
            await api.patch<Map<String, dynamic>>('/settings', data: {
              'excluded_categories': _cats, 'excluded_keywords': csvSplit(_keywords.text), 'research_exclusions': csvSplit(_exclusions.text),
            });
            ref.invalidate(settingsProvider);
          }, ok: 'Saved. New rules apply to future imports and research.'),
          child: const Text('Save privacy settings'),
        ),
        TextButton(
          style: TextButton.styleFrom(foregroundColor: Theme.of(context).colorScheme.error),
          onPressed: () async {
            if (!await confirmSheet(context, title: 'Delete your generated profile?',
                body: 'Claims, pillars, profile history and the searchable index (including embeddings) are deleted. Your imported '
                    "conversations stay until you delete them separately. This can't be undone.",
                confirmLabel: 'Delete', destructive: true)) {
              return;
            }
            if (!context.mounted) return;
            await runAction(context, () async {
              await api.post<Map<String, dynamic>>('/privacy/delete-derived', query: {'confirm': true});
              ref.invalidate(privacySummaryProvider);
            }, ok: 'Profile claims, pillars, versions and embeddings were deleted. Imported conversations remain until you delete them in My Knowledge.');
          },
          child: const Text('Delete generated profile & knowledge base'),
        ),
      ]),
    );
  }
}
