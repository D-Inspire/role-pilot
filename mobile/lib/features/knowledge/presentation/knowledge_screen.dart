import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/network/api_models.g.dart';
import '../../../core/providers.dart';
import '../../../core/status.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/app_bar.dart';
import '../../../core/ui/form_helpers.dart';
import '../../../core/ui/widgets.dart';
import 'knowledge_widgets.dart';

/// Refreshes the import list while any import is still processing (web polls every few seconds).
mixin _ImportPolling<T extends ConsumerStatefulWidget> on ConsumerState<T> {
  Timer? _poll;
  @override
  void initState() {
    super.initState();
    _poll = Timer.periodic(const Duration(seconds: 5), (_) {
      final imports = ref.read(importsProvider).valueOrNull ?? const <ImportOut>[];
      if (imports.any((i) => i.importStatus == 'processing' || i.importStatus == 'queued')) ref.invalidate(importsProvider);
    });
  }

  @override
  void dispose() {
    _poll?.cancel();
    super.dispose();
  }
}

/// My Knowledge (web parity: /knowledge).
class KnowledgeScreen extends ConsumerStatefulWidget {
  const KnowledgeScreen({super.key});
  @override
  ConsumerState<KnowledgeScreen> createState() => _KnowledgeScreenState();
}

class _KnowledgeScreenState extends ConsumerState<KnowledgeScreen> with _ImportPolling {
  bool _analyzing = false;
  final _query = TextEditingController();
  List<Map>? _hits;

  Future<void> _analyze() async {
    setState(() => _analyzing = true);
    await runAction(context, () async {
      await ref.read(apiClientProvider).post<Map<String, dynamic>>('/profile/analyze');
      ref.invalidate(profileProvider);
    }, ok: 'Profile updated from your approved data.');
    if (mounted) setState(() => _analyzing = false);
  }

  Future<void> _search() async {
    if (_query.text.trim().length < 2) return;
    await runAction(context, () async {
      final r = await ref.read(apiClientProvider).get<List<dynamic>>('/knowledge/search', query: {'q': _query.text.trim()});
      setState(() => _hits = r.cast<Map>());
    });
  }

  @override
  Widget build(BuildContext context) {
    final profile = ref.watch(profileProvider);
    return Scaffold(
      appBar: RpAppBar(title: const Text('My Knowledge')),
      body: RefreshIndicator(
        onRefresh: () async { ref.invalidate(profileProvider); ref.invalidate(importsProvider); },
        child: ListView(padding: const EdgeInsets.all(AppSpacing.s4), children: [
          Text('Your evidence-backed professional profile. Every claim links to the conversations it came from — '
              'or is clearly labelled a hypothesis.', style: Theme.of(context).textTheme.bodySmall),
          const SizedBox(height: AppSpacing.s3),
          FilledButton(onPressed: _analyzing ? null : _analyze, child: Text(_analyzing ? 'Analyzing…' : 'Analyze approved data')),
          const SizedBox(height: AppSpacing.s4),
          SectionCard(
            title: 'Import conversations',
            child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              ImportUploader(onDone: () => ref.invalidate(importsProvider)),
              const SizedBox(height: AppSpacing.s3),
              ref.watch(importsProvider).when(
                  loading: () => const LinearProgressIndicator(),
                  error: (e, _) => Text(errorText(e)),
                  data: (i) => ImportList(imports: i)),
            ]),
          ),
          const SizedBox(height: AppSpacing.s4),
          profile.when(
            loading: () => const Center(child: CircularProgressIndicator()),
            error: (e, _) => NoticeBox(text: errorText(e), tone: Tone.danger),
            data: (p) {
              final active = p.claims.where((c) => c.isActive).toList();
              return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                SectionCard(
                  title: 'Profile',
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text(p.summary.isEmpty ? 'Analyze your imported conversations to build your profile.' : p.summary),
                    Text('Profile version ${p.version}', style: Theme.of(context).textTheme.bodySmall),
                  ]),
                ),
                const SizedBox(height: AppSpacing.s4),
                SectionCard(title: 'Content pillars',
                    child: PillarList(pillars: p.pillars, onChange: () => ref.invalidate(profileProvider))),
                const SizedBox(height: AppSpacing.s4),
                SectionCard(title: 'Claims (${active.length})',
                    child: ClaimList(claims: active, onChange: () => ref.invalidate(profileProvider))),
              ]);
            },
          ),
          const SizedBox(height: AppSpacing.s4),
          SectionCard(
            title: 'Search your knowledge',
            child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              TextField(
                controller: _query,
                textInputAction: TextInputAction.search,
                onSubmitted: (_) => _search(),
                decoration: InputDecoration(
                    labelText: 'Search', suffixIcon: IconButton(icon: const Icon(Icons.search), onPressed: _search)),
              ),
              if (_hits != null) ...[
                const SizedBox(height: AppSpacing.s3),
                if (_hits!.isEmpty) const Text('No matches.'),
                for (final h in _hits!)
                  ListTile(
                    contentPadding: EdgeInsets.zero,
                    title: Text('${(h['source_reference'] as Map?)?['conversation_title'] ?? ''} · relevance ${h['score']}',
                        style: Theme.of(context).textTheme.bodySmall),
                    subtitle: Text('${h['text']}', maxLines: 3, overflow: TextOverflow.ellipsis),
                  ),
              ],
            ]),
          ),
          const SizedBox(height: AppSpacing.s4),
          const SectionCard(title: 'Conversations included in analysis', child: ConversationList()),
        ]),
      ),
    );
  }
}

const _steps = ['Import exports', 'Review conversations', 'Generate profile', 'Correct claims', 'Approve pillars',
  'Writing preferences', 'Sample posts'];

/// Onboarding (web parity: /onboarding). Automatic publishing is never enabled here — the API refuses it too.
class OnboardingScreen extends ConsumerStatefulWidget {
  const OnboardingScreen({super.key});
  @override
  ConsumerState<OnboardingScreen> createState() => _OnboardingScreenState();
}

class _OnboardingScreenState extends ConsumerState<OnboardingScreen> with _ImportPolling {
  int _step = 0;
  bool _busy = false;
  String? _error;
  String? _tone;
  String? _length;
  final _audience = TextEditingController();

  Future<void> _run(Future<void> Function() fn, [int? next]) async {
    setState(() { _busy = true; _error = null; });
    try {
      await fn();
      if (next != null) setState(() => _step = next);
    } catch (e) {
      setState(() => _error = errorText(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final api = ref.read(apiClientProvider);
    final profile = ref.watch(profileProvider).valueOrNull;
    final imports = ref.watch(importsProvider).valueOrNull ?? const <ImportOut>[];
    final succeeded = imports.where((i) => i.importStatus.startsWith('completed')).toList();
    final processing = imports.any((i) => ['pending', 'queued', 'processing'].contains(i.importStatus));
    final activeClaims = (profile?.claims ?? const <ClaimOut>[]).where((c) => c.isActive).toList();
    final generated = profile != null && (profile.summary.isNotEmpty || activeClaims.isNotEmpty);
    return Scaffold(
      appBar: RpAppBar(title: const Text('Set up RolePilot')),
      body: ListView(padding: const EdgeInsets.all(AppSpacing.s4), children: [
        const Text('A few steps to teach RolePilot about your work. You can change everything later.'),
        const SizedBox(height: AppSpacing.s3),
        Wrap(spacing: 6, runSpacing: 6, children: [
          for (final (i, s) in _steps.indexed)
            ChoiceChip(label: Text('${i + 1}. $s'), selected: i == _step, onSelected: (_) => setState(() => _step = i)),
        ]),
        const SizedBox(height: AppSpacing.s4),
        if (_error != null) ...[NoticeBox(text: _error!, tone: Tone.danger), const SizedBox(height: AppSpacing.s3)],
        switch (_step) {
          0 => SectionCard(
              title: '1. Import your ChatGPT and Claude exports',
              child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                const Text('Choose your export file to upload it. When its status shows completed, tap Continue. '
                    'A failed status explains what to fix.'),
                const SizedBox(height: AppSpacing.s3),
                ImportUploader(onDone: () => ref.invalidate(importsProvider)),
                const SizedBox(height: AppSpacing.s3),
                ImportList(imports: imports),
                if (succeeded.isEmpty && imports.isNotEmpty && !processing)
                  const NoticeBox(
                      text: 'None of your uploads were imported yet. Read the error on the failed upload, fix the file and upload again.',
                      tone: Tone.warning),
                if (processing) const Text('Processing… this updates by itself.'),
                const SizedBox(height: AppSpacing.s3),
                FilledButton(onPressed: succeeded.isEmpty ? null : () => setState(() => _step = 1), child: const Text('Continue')),
              ])),
          1 => SectionCard(
              title: '2. Choose which conversations RolePilot may learn from',
              child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                const Text("Everything is included by default. Tap Exclude on anything RolePilot shouldn't learn from, "
                    'or Delete to remove it for good.'),
                const SizedBox(height: AppSpacing.s3),
                const ConversationList(),
                FilledButton(onPressed: () => setState(() => _step = 2), child: const Text('Continue')),
              ])),
          2 => SectionCard(
              title: '3. Generate your preliminary profile',
              child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                const Text('RolePilot reads only the conversations you included. Skills are only “demonstrated” when your '
                    'own messages show hands-on work; questions count as interests.'),
                const SizedBox(height: AppSpacing.s3),
                (generated ? OutlinedButton.new : FilledButton.new)(
                  onPressed: _busy
                      ? null
                      : () => _run(() async {
                            await api.post<Map<String, dynamic>>('/profile/analyze');
                            ref.invalidate(profileProvider);
                          }),
                  child: Text(_busy ? 'Generating…' : (generated ? 'Regenerate profile' : 'Generate profile')),
                ),
                if (generated) ...[
                  const SizedBox(height: AppSpacing.s3),
                  NoticeBox(
                    tone: Tone.success,
                    text: 'Your preliminary profile (version ${profile.version})\n\n'
                        '${profile.summary.isEmpty ? 'No summary yet.' : profile.summary}\n\n'
                        "${activeClaims.length} claims · ${profile.pillars.length} proposed content pillars. Next you'll check "
                        'each claim, then approve the pillars you want to write about.',
                  ),
                  const SizedBox(height: AppSpacing.s3),
                  FilledButton(onPressed: () => setState(() => _step = 3), child: const Text('Review claims')),
                ],
              ])),
          3 => SectionCard(
              title: "4. Correct or reject anything that isn't right",
              child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                const Text("Each claim shows the evidence it came from. Approve what's right, Correct to reword it, "
                    "Reject what's wrong."),
                const SizedBox(height: AppSpacing.s3),
                if (activeClaims.isEmpty) ...[
                  const NoticeBox(text: 'No claims yet. Go to step 3 and tap Generate profile — claims come from your included conversations.'),
                  TextButton(onPressed: () => setState(() => _step = 2), child: const Text('Go to step 3')),
                ] else
                  ClaimList(claims: activeClaims, onChange: () => ref.invalidate(profileProvider)),
                FilledButton(onPressed: () => setState(() => _step = 4), child: const Text('Continue')),
              ])),
          4 => SectionCard(
              title: '5. Approve your content pillars',
              child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                const Text("Pillars are the themes you'll post about. Approve at least one to continue."),
                const SizedBox(height: AppSpacing.s3),
                if ((profile?.pillars ?? []).isEmpty)
                  const NoticeBox(text: "No pillars yet. They're proposed when you generate your profile (step 3).")
                else
                  PillarList(pillars: profile!.pillars, onChange: () => ref.invalidate(profileProvider)),
                FilledButton(
                    onPressed: (profile?.pillars ?? []).any((p) => p.status == 'approved') ? () => setState(() => _step = 5) : null,
                    child: const Text('Continue')),
              ])),
          5 => SectionCard(
              title: '6. Writing preferences and audience',
              child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                LabeledDropdown(label: 'Tone', value: _tone ?? 'thoughtful',
                    options: {for (final v in ['thoughtful', 'practical', 'conversational', 'authoritative']) v: v},
                    onChanged: (v) => setState(() => _tone = v)),
                const SizedBox(height: AppSpacing.s3),
                LabeledDropdown(label: 'Default length', value: _length ?? 'medium',
                    options: {for (final v in ['short', 'medium', 'long']) v: v}, onChanged: (v) => setState(() => _length = v)),
                const SizedBox(height: AppSpacing.s3),
                TextField(controller: _audience, maxLines: 2, decoration: const InputDecoration(
                    labelText: 'Who are you writing for?',
                    helperText: 'e.g. backend engineers at startups, junior developers learning React')),
                const SizedBox(height: AppSpacing.s3),
                FilledButton(
                  onPressed: _busy
                      ? null
                      : () => _run(() => api.patch<Map<String, dynamic>>('/settings', data: {
                            if (_tone != null) 'preferred_tone': _tone,
                            if (_length != null) 'default_length': _length,
                            if (_audience.text.trim().isNotEmpty) 'target_audience': _audience.text.trim(),
                          }), 6),
                  child: const Text('Save and continue'),
                ),
              ])),
          _ => SectionCard(
              title: '7. Review sample posts',
              child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                const Text('Discover topics and generate a few drafts. Every draft waits in your Approval Queue — nothing is '
                    'published automatically.'),
                const SizedBox(height: AppSpacing.s3),
                FilledButton(
                  onPressed: _busy
                      ? null
                      : () => _run(() async {
                            await api.post<Map<String, dynamic>>('/topics/discover');
                            await api.post<Map<String, dynamic>>('/onboarding/complete');
                            ref.invalidate(dashboardProvider);
                            ref.invalidate(topicsProvider);
                            if (context.mounted) context.go('/topics');
                          }),
                  child: Text(_busy ? 'Working…' : 'Discover topics and finish'),
                ),
                TextButton(onPressed: () => context.go('/home'), child: const Text('Skip for now')),
              ])),
        },
      ]),
    );
  }
}
