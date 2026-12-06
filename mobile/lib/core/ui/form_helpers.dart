import 'package:dio/dio.dart';
import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

import '../theme/app_tokens.dart';
import 'widgets.dart';

/// Lets the user pick one file and returns it as a multipart upload (bytes work on Android, iOS and web).
Future<MultipartFile?> pickUpload(List<String> extensions) async {
  final f = await FilePicker.pickFile(type: FileType.custom, allowedExtensions: extensions);
  if (f == null) return null;
  return MultipartFile.fromBytes(await f.readAsBytes(), filename: f.name);
}

/// Opens an https link in the system browser. Untrusted links are shown, never followed silently.
Future<void> openLink(BuildContext context, String url) async {
  final uri = Uri.tryParse(url);
  if (uri == null || !await launchUrl(uri, mode: LaunchMode.externalApplication)) {
    if (context.mounted) showMessage(context, "Couldn't open $url");
  }
}

String csvJoin(List<dynamic> items) => items.join(', ');
List<String> csvSplit(String s) => s.split(',').map((x) => x.trim()).where((x) => x.isNotEmpty).toList();
String humanize(String s) => s.replaceAll('_', ' ');

/// Dropdown over string values with human-readable labels.
class LabeledDropdown extends StatelessWidget {
  const LabeledDropdown({super.key, required this.label, required this.value, required this.options, required this.onChanged});
  final String label;
  final String value;
  final Map<String, String> options; // value → label
  final ValueChanged<String> onChanged;
  @override
  Widget build(BuildContext context) => DropdownButtonFormField<String>(
        initialValue: options.containsKey(value) ? value : options.keys.first,
        isExpanded: true,
        decoration: InputDecoration(labelText: label),
        items: [for (final e in options.entries) DropdownMenuItem(value: e.key, child: Text(e.value))],
        onChanged: (v) => v == null ? null : onChanged(v),
      );
}

/// Multi-select as filter chips (the web's checkbox groups).
class MultiChips extends StatelessWidget {
  const MultiChips({super.key, required this.label, required this.options, required this.selected, required this.onChanged});
  final String label;
  final List<String> options;
  final List<String> selected;
  final ValueChanged<List<String>> onChanged;
  @override
  Widget build(BuildContext context) => Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text(label, style: Theme.of(context).textTheme.labelLarge),
        const SizedBox(height: AppSpacing.s2),
        Wrap(spacing: 6, runSpacing: 6, children: [
          for (final o in options)
            FilterChip(
              label: Text(humanize(o)),
              selected: selected.contains(o),
              onSelected: (on) => onChanged(on ? [...selected, o] : selected.where((x) => x != o).toList()),
            ),
        ]),
      ]);
}

/// Runs an API action with a snackbar for the outcome — the pattern every screen uses for buttons.
Future<bool> runAction(BuildContext context, Future<void> Function() fn, {String? ok}) async {
  try {
    await fn();
    if (ok != null && context.mounted) showMessage(context, ok);
    return true;
  } catch (e) {
    if (context.mounted) showMessage(context, errorText(e));
    return false;
  }
}

/// A label/value row used in detail sections.
class KeyValue extends StatelessWidget {
  const KeyValue(this.k, this.v, {super.key});
  final String k;
  final String v;
  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(bottom: 4),
        child: Text.rich(TextSpan(children: [
          TextSpan(text: '$k: ', style: Theme.of(context).textTheme.bodySmall),
          TextSpan(text: v),
        ])),
      );
}

String fmtDate(String? iso) {
  final d = iso == null ? null : DateTime.tryParse(iso)?.toLocal();
  if (d == null) return '—';
  String two(int n) => n.toString().padLeft(2, '0');
  return '${d.year}-${two(d.month)}-${two(d.day)} ${two(d.hour)}:${two(d.minute)}';
}

/// Password field with a show/hide toggle (used on every auth form).
class PasswordField extends StatefulWidget {
  const PasswordField({super.key, required this.controller, required this.label, this.helperText, this.validator,
      this.autofillHints = const [AutofillHints.password]});
  final TextEditingController controller;
  final String label;
  final String? helperText;
  final FormFieldValidator<String>? validator;
  final Iterable<String> autofillHints;
  @override
  State<PasswordField> createState() => _PasswordFieldState();
}

class _PasswordFieldState extends State<PasswordField> {
  bool _visible = false;
  @override
  Widget build(BuildContext context) => TextFormField(
        controller: widget.controller,
        obscureText: !_visible,
        autofillHints: widget.autofillHints,
        validator: widget.validator,
        decoration: InputDecoration(
          labelText: widget.label,
          helperText: widget.helperText,
          prefixIcon: const Icon(Icons.lock_outline_rounded),
          suffixIcon: IconButton(
            tooltip: _visible ? 'Hide ${widget.label.toLowerCase()}' : 'Show ${widget.label.toLowerCase()}',
            icon: Icon(_visible ? Icons.visibility_off_outlined : Icons.visibility_outlined),
            onPressed: () => setState(() => _visible = !_visible),
          ),
        ),
      );
}
