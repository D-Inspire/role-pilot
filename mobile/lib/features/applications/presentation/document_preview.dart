import 'package:flutter/material.dart';

import '../../../core/theme/app_tokens.dart';

/// Read-only, print-like rendering of a CV variant or cover letter (web parity: DocumentPreview.tsx) — the small
/// Markdown subset the package builder emits: #/##/### headings, "- " bullets and **bold**.
class DocumentPreview extends StatelessWidget {
  const DocumentPreview({super.key, required this.text});
  final String text;

  static final _bullet = RegExp(r'^\s*[-•*]\s+');

  TextSpan _inline(String line, TextStyle? base) {
    final parts = line.split(RegExp(r'(\*\*[^*]+\*\*)'));
    final matches = RegExp(r'\*\*([^*]+)\*\*').allMatches(line).toList();
    final spans = <TextSpan>[];
    for (var i = 0; i < parts.length; i++) {
      spans.add(TextSpan(text: parts[i]));
      if (i < matches.length) spans.add(TextSpan(text: matches[i].group(1), style: const TextStyle(fontWeight: FontWeight.w700)));
    }
    return TextSpan(style: base, children: spans);
  }

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context).textTheme;
    final c = Theme.of(context).colorScheme;
    final children = <Widget>[];
    for (final raw in text.split('\n')) {
      final line = raw.trimRight();
      if (line.trim().isEmpty) {
        children.add(const SizedBox(height: AppSpacing.s2));
      } else if (line.startsWith('# ')) {
        children.add(Text(line.substring(2), style: t.headlineSmall));
      } else if (line.startsWith('## ')) {
        children.add(Padding(
          padding: const EdgeInsets.only(top: AppSpacing.s2),
          child: Text(line.substring(3).toUpperCase(), style: t.labelLarge?.copyWith(letterSpacing: 0.8)),
        ));
        children.add(Divider(height: 8, color: c.outlineVariant));
      } else if (line.startsWith('### ')) {
        children.add(Text.rich(_inline(line.substring(4), t.titleSmall)));
      } else if (_bullet.hasMatch(line)) {
        children.add(Padding(
          padding: const EdgeInsets.only(left: AppSpacing.s2, top: 2),
          child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
            const Text('•  '),
            Expanded(child: Text.rich(_inline(line.replaceFirst(_bullet, ''), t.bodyMedium))),
          ]),
        ));
      } else {
        children.add(Text.rich(_inline(line, t.bodyMedium)));
      }
    }
    return Semantics(
      container: true,
      child: Container(
        padding: const EdgeInsets.all(AppSpacing.s4),
        decoration: BoxDecoration(
          color: c.surface,
          border: Border.all(color: c.outlineVariant),
          borderRadius: BorderRadius.circular(AppRadius.sm),
        ),
        child: SelectionArea(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: children)),
      ),
    );
  }
}
