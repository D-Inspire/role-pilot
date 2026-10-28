import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../providers.dart';
import '../theme/app_theme.dart';
import 'widgets.dart';

/// Emergency pause reachable from Home in two taps (button + confirm) — MOB-004. The UI shows only
/// the state confirmed by the backend; there is no optimistic toggle.
class EmergencyPauseButton extends ConsumerStatefulWidget {
  const EmergencyPauseButton({super.key});

  @override
  ConsumerState<EmergencyPauseButton> createState() => _EmergencyPauseButtonState();
}

class _EmergencyPauseButtonState extends ConsumerState<EmergencyPauseButton> {
  bool _busy = false;

  Future<void> _toggle(bool paused) async {
    final ok = await confirmSheet(
      context,
      title: paused ? 'Resume automation?' : 'Pause all automation?',
      body: paused
          ? 'Scheduled posts can publish again and application submissions will be accepted.'
          : 'Every scheduled or automatic post stops before it is sent, and no application submission can start. '
              'Anything already being sent may still complete — its real outcome will be reported.',
      confirmLabel: paused ? 'Resume' : 'Pause everything',
      destructive: !paused,
    );
    if (!ok || !mounted) return;
    if (!await ref.read(biometricGateProvider).confirm(paused ? 'Resume automation' : 'Pause automation')) return;
    setState(() => _busy = true);
    try {
      final api = ref.read(apiClientProvider);
      await api.post<Map<String, dynamic>>('/publishing/pause', data: {'paused': !paused});
      await api.post<Map<String, dynamic>>('/jobs/pause', data: {'scope': 'submissions', 'paused': !paused});
      ref.invalidate(policyProvider);
      ref.invalidate(dashboardProvider);
    } catch (e) {
      if (mounted) showMessage(context, errorText(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final policy = ref.watch(policyProvider);
    final c = context.colors;
    final paused = policy.valueOrNull?['publishing_paused'] == true;
    return SizedBox(
      width: double.infinity,
      child: FilledButton.icon(
        key: const Key('emergency-pause'),
        style: FilledButton.styleFrom(
          backgroundColor: paused ? c.warningSoft : c.dangerSoft,
          foregroundColor: paused ? c.warningText : c.dangerText,
          side: BorderSide(color: (paused ? c.warning : c.danger).withValues(alpha: 0.6)),
        ),
        onPressed: policy.hasValue && !_busy ? () => _toggle(paused) : null,
        icon: Icon(paused ? Icons.play_arrow : Icons.pause),
        label: Text(paused ? 'Automation paused — resume' : 'Pause all automation'),
      ),
    );
  }
}
