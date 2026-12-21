import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../../core/network/api_client.dart';
import '../../../core/providers.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/widgets.dart';

/// "Apply manually" (web parity: ExportPanel.tsx): the tailored CV and cover letter as PDFs, plus one-tap copies of
/// the cover letter, CV text and each answer for pasting into an employer's form. Always the saved revision.
class ExportPanel extends ConsumerStatefulWidget {
  const ExportPanel({super.key, required this.appId, required this.coverLetter, required this.resume,
      required this.answers, required this.dirty});
  final String appId;
  final String coverLetter;
  final String resume;
  final List<({String question, String answer})> answers;
  final bool dirty;
  @override
  ConsumerState<ExportPanel> createState() => _ExportPanelState();
}

class _ExportPanelState extends ConsumerState<ExportPanel> {
  String? _busy;

  Future<void> _download(String kind) async {
    setState(() => _busy = kind);
    try {
      final r = await ref.read(apiClientProvider).post<Map<String, dynamic>>(
          '/applications/${widget.appId}/documents/$kind/download-link');
      // The short-lived link is the credential, so the phone's browser can save the PDF to Downloads.
      final ok = await launchUrl(Uri.parse('$apiBaseUrl${r['url']}'), mode: LaunchMode.externalApplication);
      if (!ok && mounted) showMessage(context, "Couldn't open the download. Try again.");
    } catch (e) {
      if (mounted) showMessage(context, errorText(e));
    } finally {
      if (mounted) setState(() => _busy = null);
    }
  }

  Future<void> _copy(String label, String text) async {
    await Clipboard.setData(ClipboardData(text: text));
    if (mounted) showMessage(context, '$label copied.');
  }

  static String _plain(String md) => md.replaceAll(RegExp(r'^#{1,3}\s+', multiLine: true), '').replaceAll('**', '');

  @override
  Widget build(BuildContext context) {
    final answers = widget.answers.where((a) => a.answer.trim().isNotEmpty).toList();
    return SectionCard(
      title: 'Apply manually',
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Text("Download the tailored documents, then paste anything the employer's form asks for.",
            style: Theme.of(context).textTheme.bodySmall),
        const SizedBox(height: AppSpacing.s3),
        FilledButton.tonalIcon(
          onPressed: _busy != null || widget.dirty ? null : () => _download('cv'),
          icon: const Icon(Icons.picture_as_pdf_outlined),
          label: const Text('Download CV (PDF)'),
        ),
        const SizedBox(height: AppSpacing.s2),
        FilledButton.tonalIcon(
          onPressed: _busy != null || widget.dirty ? null : () => _download('cover_letter'),
          icon: const Icon(Icons.picture_as_pdf_outlined),
          label: const Text('Download cover letter (PDF)'),
        ),
        const SizedBox(height: AppSpacing.s2),
        OutlinedButton.icon(
          onPressed: () => _copy('Cover letter', widget.coverLetter),
          icon: const Icon(Icons.copy),
          label: const Text('Copy cover letter'),
        ),
        const SizedBox(height: AppSpacing.s2),
        OutlinedButton.icon(
          onPressed: () => _copy('CV text', _plain(widget.resume)),
          icon: const Icon(Icons.copy),
          label: const Text('Copy CV text'),
        ),
        for (final a in answers)
          ListTile(
            contentPadding: EdgeInsets.zero,
            dense: true,
            title: Text(a.question, maxLines: 2, overflow: TextOverflow.ellipsis),
            trailing: IconButton(
              tooltip: 'Copy answer: ${a.question}',
              icon: const Icon(Icons.copy),
              onPressed: () => _copy('Answer', a.answer),
            ),
          ),
        if (widget.dirty)
          Text('Save your edits first — downloads use the saved revision.', style: Theme.of(context).textTheme.bodySmall),
      ]),
    );
  }
}
