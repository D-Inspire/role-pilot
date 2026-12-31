import 'dart:convert';
import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../../core/network/api_client.dart';
import '../../../core/network/api_models.g.dart';
import '../../../core/providers.dart';
import '../../../core/status.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/app_bar.dart';
import '../../../core/ui/form_helpers.dart';
import '../../../core/ui/widgets.dart';

const _colorLabels = {'heading': 'Headings', 'accent': 'Accent', 'text': 'Body text', 'muted': 'Secondary text'};
final _hex = RegExp(r'^#[0-9A-Fa-f]{6}$');

/// WCAG contrast on white — shown live as guidance only; the server enforces the rule when saving.
double contrastOnWhite(String hex) {
  if (!_hex.hasMatch(hex)) return 0;
  double ch(int i) {
    final c = int.parse(hex.substring(i, i + 2), radix: 16) / 255;
    return c <= 0.03928 ? c / 12.92 : math.pow((c + 0.055) / 1.055, 2.4).toDouble();
  }
  final lum = 0.2126 * ch(1) + 0.7152 * ch(3) + 0.0722 * ch(5);
  return ((1.05 / (lum + 0.05)) * 100).round() / 100;
}

Color _color(String hex) => _hex.hasMatch(hex) ? Color(int.parse('FF${hex.substring(1)}', radix: 16)) : const Color(0x00000000);

final cvCatalogProvider = FutureProvider.autoDispose<CvCatalogOut>((ref) async =>
    CvCatalogOut.fromJson(await ref.read(apiClientProvider).get<Map<String, dynamic>>('/cv-styles/catalog')));
final cvStyleProvider = FutureProvider.autoDispose<CvStyleOut>((ref) async =>
    CvStyleOut.fromJson(await ref.read(apiClientProvider).get<Map<String, dynamic>>('/me/cv-style')));

/// Settings → CV design (web parity: /settings/cv-design, PRD v1.2 Phases 5–6).
class CvDesignScreen extends ConsumerStatefulWidget {
  const CvDesignScreen({super.key});
  @override
  ConsumerState<CvDesignScreen> createState() => _CvDesignScreenState();
}

class _CvDesignScreenState extends ConsumerState<CvDesignScreen> {
  Map<String, dynamic>? _style;
  String _saved = '';
  bool _isDefault = true;
  List<Map<String, dynamic>> _problems = [];
  String? _busy;
  String? _error;
  final _colorCtrls = {for (final k in _colorLabels.keys) k: TextEditingController()};

  @override
  void dispose() {
    for (final c in _colorCtrls.values) {
      c.dispose();
    }
    super.dispose();
  }

  void _load(CvStyleOut s) {
    _style = jsonDecode(jsonEncode(s.style.toJson())) as Map<String, dynamic>;
    _saved = jsonEncode(_style);
    _isDefault = s.isDefault;
    _syncColorFields();
  }

  void _syncColorFields() {
    final colors = Map<String, dynamic>.from(_style!['colors'] as Map);
    for (final k in _colorLabels.keys) {
      if (_colorCtrls[k]!.text != colors[k]) _colorCtrls[k]!.text = '${colors[k]}';
    }
  }

  void _set(String key, Object? value) => setState(() {
        _style![key] = value;
        _problems = [];
        _error = null;
      });

  void _setColor(String key, String value) => setState(() {
        final colors = Map<String, dynamic>.from(_style!['colors'] as Map)..[key] = value.toUpperCase();
        _style!['colors'] = colors;
        _style!['palette'] = null;
        _problems = [];
      });

  Future<void> _run(String label, Future<void> Function() fn) async {
    setState(() { _busy = label; _error = null; });
    try {
      await fn();
    } on ApiException catch (e) {
      setState(() {
        _error = e.message;
        _problems = ((e.details['problems'] as List?) ?? []).map((p) => Map<String, dynamic>.from(p as Map)).toList();
      });
    } catch (e) {
      setState(() => _error = errorText(e));
    } finally {
      if (mounted) setState(() => _busy = null);
    }
  }

  @override
  Widget build(BuildContext context) {
    final catalog = ref.watch(cvCatalogProvider);
    final saved = ref.watch(cvStyleProvider);
    return Scaffold(
      appBar: const RpAppBar(title: Text('CV design')),
      body: catalog.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => Padding(padding: const EdgeInsets.all(AppSpacing.s4), child: NoticeBox(text: errorText(e), tone: Tone.danger)),
        data: (cat) => saved.when(
          loading: () => const Center(child: CircularProgressIndicator()),
          error: (e, _) => Padding(padding: const EdgeInsets.all(AppSpacing.s4), child: NoticeBox(text: errorText(e), tone: Tone.danger)),
          data: (s) {
            if (_style == null) _load(s);
            return _body(context, cat);
          },
        ),
      ),
    );
  }

  Widget _body(BuildContext context, CvCatalogOut cat) {
    final st = _style!;
    final colors = Map<String, dynamic>.from(st['colors'] as Map);
    final order = List<String>.from(st['section_order'] as List);
    final hidden = List<String>.from(st['hidden_sections'] as List);
    final dirty = jsonEncode(st) != _saved;
    final api = ref.read(apiClientProvider);
    String sectionLabel(String k) => cat.sections.firstWhere((x) => x.key == k, orElse: () => CvSectionOut(key: k, label: k)).label;
    return ListView(padding: const EdgeInsets.all(AppSpacing.s4), children: [
      Text('Choose how your tailored CVs look. Applies to every CV you download or email; confirmed applications keep '
          'the design they were confirmed with.', style: Theme.of(context).textTheme.bodySmall),
      if (_error != null) ...[const SizedBox(height: AppSpacing.s3), NoticeBox(text: _error!, tone: Tone.danger)],
      const SizedBox(height: AppSpacing.s3),
      SectionCard(
        title: 'Template',
        icon: Icons.view_quilt_outlined,
        child: RadioGroup<String>(
          groupValue: '${st['template']}',
          onChanged: (v) => _set('template', v),
          child: Column(children: [
            for (final t in cat.templates)
              RadioListTile<String>(
                key: Key('template-${t.key}'),
                contentPadding: EdgeInsets.zero,
                value: t.key,
                title: Row(children: [
                  Flexible(child: Text(t.label)),
                  const SizedBox(width: AppSpacing.s2),
                  ToneChip(tone: t.atsFriendly ? Tone.success : Tone.warning, label: t.atsFriendly ? 'ATS-friendly' : 'Less ATS-friendly'),
                ]),
                subtitle: Text(t.description),
              ),
          ]),
        ),
      ),
      const SizedBox(height: AppSpacing.s3),
      SectionCard(
        title: 'Colours',
        icon: Icons.palette_outlined,
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Wrap(spacing: AppSpacing.s2, runSpacing: AppSpacing.s2, children: [
            for (final p in cat.palettes)
              ChoiceChip(
                key: Key('palette-${p.key}'),
                selected: st['palette'] == p.key,
                avatar: CircleAvatar(backgroundColor: _color(p.colors.accent), radius: 8),
                label: Text(p.label),
                onSelected: (_) => setState(() {
                  st['palette'] = p.key;
                  st['colors'] = p.colors.toJson();
                  _problems = [];
                  _syncColorFields();
                }),
              ),
            ChoiceChip(selected: st['palette'] == null, label: const Text('Custom'), onSelected: null),
          ]),
          const SizedBox(height: AppSpacing.s3),
          for (final k in _colorLabels.keys) ...[
            Builder(builder: (context) {
              final value = '${colors[k]}';
              final ratio = contrastOnWhite(value);
              final need = cat.minContrast[k] ?? 4.5;
              final problem = _problems.where((p) => p['field'] == k).firstOrNull;
              return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Row(children: [
                  Container(width: 28, height: 28, decoration: BoxDecoration(color: _color(value), borderRadius: BorderRadius.circular(6),
                      border: Border.all(color: context.colors.border))),
                  const SizedBox(width: AppSpacing.s2),
                  Expanded(
                    child: TextField(
                      key: Key('color-$k'),
                      controller: _colorCtrls[k],
                      maxLength: 7,
                      decoration: InputDecoration(labelText: _colorLabels[k], counterText: ''),
                      onChanged: (v) => _setColor(k, v),
                    ),
                  ),
                  const SizedBox(width: AppSpacing.s2),
                  ToneChip(tone: ratio >= need ? Tone.success : Tone.danger,
                      label: '${ratio.toStringAsFixed(1)}:1 ${ratio >= need ? 'readable' : 'needs $need:1'}'),
                ]),
                if (problem != null)
                  TextButton(
                    onPressed: () {
                      _setColor(k, '${problem['suggestion']}');
                      _syncColorFields();
                    },
                    child: Text('Use ${problem['suggestion']} instead'),
                  ),
              ]);
            }),
            const SizedBox(height: AppSpacing.s2),
          ],
        ]),
      ),
      const SizedBox(height: AppSpacing.s3),
      SectionCard(
        title: 'Font',
        icon: Icons.font_download_outlined,
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          LabeledDropdown(
            label: 'Font',
            value: '${st['font']}',
            options: {for (final f in cat.fonts) f.key: '${f.label} (${f.kind == 'serif' ? 'serif' : 'sans-serif'})'},
            onChanged: (v) => _set('font', v),
          ),
          Text('Names with accents or Yoruba letters (Ọ, Ṣ, ẹ) always print correctly.', style: Theme.of(context).textTheme.bodySmall),
        ]),
      ),
      const SizedBox(height: AppSpacing.s3),
      SectionCard(
        title: 'Sections',
        icon: Icons.reorder_rounded,
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Text('Drag to reorder; untick to hide. Hiding only changes how the CV looks — nothing is deleted.',
              style: Theme.of(context).textTheme.bodySmall),
          ReorderableListView(
            shrinkWrap: true,
            physics: const NeverScrollableScrollPhysics(),
            buildDefaultDragHandles: true,
            onReorder: (from, to) {
              final next = [...order];
              final item = next.removeAt(from);
              next.insert(to > from ? to - 1 : to, item);
              _set('section_order', next);
            },
            children: [
              for (final k in order)
                CheckboxListTile(
                  key: Key('section-$k'),
                  contentPadding: EdgeInsets.zero,
                  controlAffinity: ListTileControlAffinity.leading,
                  value: !hidden.contains(k),
                  title: Text(sectionLabel(k)),
                  onChanged: (v) => _set('hidden_sections', v == true ? hidden.where((h) => h != k).toList() : [...hidden, k]),
                ),
            ],
          ),
        ]),
      ),
      const SizedBox(height: AppSpacing.s4),
      OutlinedButton.icon(
        key: const Key('cv-preview'),
        icon: const Icon(Icons.picture_as_pdf_outlined),
        label: const Text('Preview PDF'),
        onPressed: _busy != null ? null : () => _run('preview', () async {
          final r = await api.post<Map<String, dynamic>>('/cv-styles/preview-link', data: {'style': st});
          await launchUrl(Uri.parse('$apiBaseUrl${r['url']}'), mode: LaunchMode.externalApplication);
        }),
      ),
      const SizedBox(height: AppSpacing.s2),
      FilledButton(
        key: const Key('cv-save'),
        onPressed: !dirty || _busy != null ? null : () => _run('save', () async {
          final r = CvStyleOut.fromJson(await api.put<Map<String, dynamic>>('/me/cv-style', data: st));
          setState(() => _load(r));
          ref.invalidate(cvStyleProvider);
          if (context.mounted) showMessage(context, 'Saved. Every CV you download or email now uses this design.');
        }),
        child: const Text('Save as my CV design'),
      ),
      if (!_isDefault)
        TextButton(
          onPressed: _busy != null ? null : () => _run('reset', () async {
            final r = CvStyleOut.fromJson(await api.delete<Map<String, dynamic>>('/me/cv-style'));
            setState(() => _load(r));
            ref.invalidate(cvStyleProvider);
          }),
          child: const Text('Reset to standard'),
        ),
      const SizedBox(height: AppSpacing.s2),
      Text('Applies to your CV only — cover letters keep their simple layout.', style: Theme.of(context).textTheme.bodySmall),
    ]);
  }
}
