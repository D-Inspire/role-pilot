import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../../core/network/api_client.dart';
import '../../../core/network/api_models.g.dart';
import '../../../core/providers.dart';
import '../../../core/status.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/app_bar.dart';
import '../../../core/ui/form_helpers.dart';
import '../../../core/ui/widgets.dart';
import 'jobs_screen.dart';

final jobDetailProvider = FutureProvider.autoDispose.family<JobDetailOut, String>((ref, id) async =>
    JobDetailOut.fromJson(await ref.read(apiClientProvider).get<Map<String, dynamic>>('/jobs/$id')));

/// Shows the verified destination domain before leaving the app (MOB-009).
Future<void> openOfficialPage(BuildContext context, String url) async {
  final uri = Uri.parse(url);
  final ok = await confirmSheet(context,
      title: 'Open the official page?',
      body: 'You’ll go to ${uri.host}. Check that it matches the employer before entering any details.',
      confirmLabel: 'Open in browser');
  if (ok) await launchUrl(uri, mode: LaunchMode.externalApplication);
}

const _componentLabels = {
  'skills': 'Skills & evidence', 'role': 'Role fit', 'eligibility': 'Remote eligibility', 'seniority': 'Seniority',
  'compensation': 'Compensation', 'freshness': 'Freshness', 'credibility': 'Credibility',
};

class JobDetailScreen extends ConsumerWidget {
  const JobDetailScreen({super.key, required this.id});
  final String id;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final api = ref.read(apiClientProvider);
    Future<void> act(Future<void> Function() fn, String ok) async {
      try {
        await fn();
        ref.invalidate(jobDetailProvider(id));
        ref.invalidate(jobsProvider);
        if (context.mounted) showMessage(context, ok);
      } catch (e) {
        if (context.mounted) showMessage(context, errorText(e));
      }
    }

    Future<void> prepare({bool ack = false}) async {
      try {
        final app = await api.post<Map<String, dynamic>>('/jobs/$id/prepare-application',
            data: {'acknowledge_risk': ack}, idempotent: true);
        if (context.mounted) context.push('/applications/${app['id']}');
      } on ApiException catch (e) {
        if (!context.mounted) return;
        if (e.code == 'suspected_fraud' &&
            await confirmSheet(context,
                title: 'Strong scam signals',
                body: 'Never pay fees or send bank details or identity documents before a real interview. Prepare anyway only '
                    'if you verified the employer independently.',
                confirmLabel: 'I verified — prepare',
                destructive: true)) {
          await prepare(ack: true);
        } else if (context.mounted) {
          showMessage(context, e.message);
        }
      }
    }

    return Scaffold(
      appBar: RpAppBar(title: const Text('Job')),
      body: AsyncBody(
        value: ref.watch(jobDetailProvider(id)),
        onRetry: () => ref.invalidate(jobDetailProvider(id)),
        builder: (d) {
          final l = d.listing;
          final m = d.match;
          final comps = Map<String, dynamic>.from((m.scoreBreakdownJson['components'] as Map?) ?? {});
          final unknown = ((m.scoreBreakdownJson['unknown'] as List?) ?? []).cast<String>().toSet();
          return ListView(padding: const EdgeInsets.all(AppSpacing.s4), children: [
            Text('J-${l.refNumber} · ${l.title}', style: Theme.of(context).textTheme.titleLarge),
            Text('${l.employerName}${l.employerDomain != null ? ' · ${l.employerDomain}' : ''}'),
            const SizedBox(height: 8),
            Wrap(spacing: 6, runSpacing: 6, children: [
              StatusChip(l.listingStatus),
              ScoreChip(m.score, excluded: m.hardExcluded),
              ToneChip(tone: Tone.neutral, label: 'Last checked ${l.lastCheckedAt.substring(0, 10)}'),
            ]),
            const SizedBox(height: AppSpacing.s4),
            SectionCard(
              title: 'Location eligibility',
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text('Employer’s wording: “${l.eligibilityText ?? 'not stated'}”'),
                const SizedBox(height: 4),
                ToneChip(
                    tone: l.eligibilityStatus == 'unclear' ? Tone.warning : Tone.neutral,
                    label: eligibilityLabels[l.eligibilityStatus] ?? l.eligibilityStatus),
                const SizedBox(height: 4),
                Text('Remote: ${l.remoteStatus}${l.eligibleRegions.isNotEmpty ? ' · Regions: ${l.eligibleRegions.join(', ')}' : ''}',
                    style: Theme.of(context).textTheme.bodySmall),
                if (l.eligibilityStatus == 'unclear')
                  const Text("RolePilot never assumes you're eligible. Check with the employer."),
              ]),
            ),
            const SizedBox(height: AppSpacing.s3),
            SectionCard(
              title: 'Why it matches',
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(m.explanation),
                const SizedBox(height: 8),
                Wrap(spacing: 6, runSpacing: 6, children: [
                  for (final s in m.matchedSkills.cast<String>()) ToneChip(tone: Tone.success, icon: Icons.check, label: s),
                  for (final s in m.adjacentSkills.cast<String>()) ToneChip(tone: Tone.accent, label: '$s (adjacent)'),
                  for (final s in m.missingSkills.cast<String>()) ToneChip(tone: Tone.neutral, label: '$s (missing)'),
                ]),
                if (m.hardExcluded)
                  Padding(
                    padding: const EdgeInsets.only(top: 8),
                    child: Text('Excluded by your rules: ${m.exclusionReasons.join(', ')}',
                        style: TextStyle(color: Theme.of(context).colorScheme.error)),
                  ),
              ]),
            ),
            const SizedBox(height: AppSpacing.s3),
            SectionCard(
              title: 'Score breakdown',
              child: Column(children: [
                for (final e in comps.entries)
                  Padding(
                    padding: const EdgeInsets.symmetric(vertical: 4),
                    child: Row(children: [
                      Expanded(child: Text(_componentLabels[e.key] ?? e.key)),
                      Text(unknown.contains(e.key) ? 'unknown' : '${(e.value as num).round()}'),
                    ]),
                  ),
                Text('${m.scoreBreakdownJson['disclaimer'] ?? ''}', style: Theme.of(context).textTheme.bodySmall),
              ]),
            ),
            const SizedBox(height: AppSpacing.s3),
            SectionCard(
              title: 'Requirements',
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                const Text('Required', style: TextStyle(fontWeight: FontWeight.w600)),
                for (final r in d.requirementsRequired.cast<String>()) Text('• $r'),
                if (d.requirementsPreferred.isNotEmpty) ...[
                  const SizedBox(height: 8),
                  const Text('Preferred', style: TextStyle(fontWeight: FontWeight.w600)),
                  for (final r in d.requirementsPreferred.cast<String>()) Text('• $r'),
                ],
              ]),
            ),
            const SizedBox(height: AppSpacing.s3),
            SectionCard(
              title: 'Risk signals',
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                if (l.riskFlags.isEmpty) const Text('No warning signs found. Still verify the employer yourself.'),
                for (final f in l.riskFlags.cast<Map>())
                  Padding(
                    padding: const EdgeInsets.only(bottom: 6),
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      ToneChip(
                          tone: f['severity'] == 'high' ? Tone.danger : (f['severity'] == 'warning' ? Tone.warning : Tone.neutral),
                          icon: Icons.warning_amber,
                          label: '${f['detail']}'),
                      if (f['evidence'] != null) Text('Evidence: “${f['evidence']}”', style: Theme.of(context).textTheme.bodySmall),
                    ]),
                  ),
                Text('Indicators only — not a determination of fraud.', style: Theme.of(context).textTheme.bodySmall),
              ]),
            ),
            const SizedBox(height: AppSpacing.s3),
            SectionCard(
              title: 'Source & freshness',
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                KeyValue('Posted', fmtDate(l.postedAt)),
                KeyValue('Deadline', fmtDate(l.deadlineAt)),
                KeyValue('Last checked', fmtDate(l.lastCheckedAt)),
                KeyValue('Verification', l.verificationStatus),
                for (final p in d.provenance)
                  InkWell(
                    onTap: () => openOfficialPage(context, p.sourceUrl),
                    child: Text('Source: ${p.sourceUrl}', maxLines: 1, overflow: TextOverflow.ellipsis,
                        style: TextStyle(color: Theme.of(context).colorScheme.primary)),
                  ),
              ]),
            ),
            const SizedBox(height: AppSpacing.s3),
            SectionCard(
              title: 'Listing (as published by the source)',
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                if (l.injectionSuspected)
                  const NoticeBox(
                      text: 'This listing contains instructions aimed at automated tools. They are shown as text and ignored.',
                      tone: Tone.warning),
                const SizedBox(height: 4),
                SelectableText(d.descriptionText),
              ]),
            ),
            const SizedBox(height: AppSpacing.s3),
            _JobFeedback(onSend: (label) => act(() => api.post<Map<String, dynamic>>('/jobs/$id/feedback', data: {'label': label}),
                'Thanks — this tunes ranking only; your exclusion rules stay as you set them.')),
            const SizedBox(height: AppSpacing.s4),
            FilledButton(
              onPressed: ['expired', 'closed'].contains(l.listingStatus) ? null : () => prepare(),
              child: Text(d.applicationId != null ? 'Re-prepare application' : 'Prepare application'),
            ),
            if (d.applicationId != null)
              TextButton(onPressed: () => context.push('/applications/${d.applicationId}'), child: const Text('Open application review')),
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 4),
              child: Text('Preparing builds a package for your review. It never submits anything.', textAlign: TextAlign.center),
            ),
            OutlinedButton(onPressed: () => openOfficialPage(context, l.canonicalUrl), child: const Text('Open official listing')),
            Row(children: [
              Expanded(
                  child: TextButton(
                      onPressed: () => act(() => api.post<Map<String, dynamic>>('/jobs/$id/save'), 'Saved.'), child: const Text('Save'))),
              Expanded(
                  child: TextButton(
                      onPressed: () => act(() => api.post<Map<String, dynamic>>('/jobs/$id/dismiss', data: {}), 'Dismissed.'),
                      child: const Text('Dismiss'))),
            ]),
          ]);
        },
      ),
    );
  }
}

class _JobFeedback extends StatefulWidget {
  const _JobFeedback({required this.onSend});
  final void Function(String label) onSend;
  @override
  State<_JobFeedback> createState() => _JobFeedbackState();
}

class _JobFeedbackState extends State<_JobFeedback> {
  String _label = 'relevant';
  @override
  Widget build(BuildContext context) => SectionCard(
        title: 'Feedback',
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          LabeledDropdown(
            label: 'This job is…',
            value: _label,
            options: {for (final v in ['relevant', 'not_relevant', 'applied', 'interview', 'rejected', 'offer', 'scam']) v: humanize(v)},
            onChanged: (v) => setState(() => _label = v),
          ),
          const SizedBox(height: 8),
          OutlinedButton(onPressed: () => widget.onSend(_label), child: const Text('Send feedback')),
        ]),
      );
}
