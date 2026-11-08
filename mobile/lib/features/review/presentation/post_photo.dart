import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../../core/network/api_models.g.dart';
import '../../../core/providers.dart';
import '../../../core/status.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/theme/app_tokens.dart';
import '../../../core/ui/widgets.dart';

/// Mobile twin of the web PostPhoto card: the post's real, openly licensed photo (never AI-generated),
/// or why the post is text-only. The server picks and validates photos; the app sends only provider + id.
class PostPhotoCard extends ConsumerWidget {
  const PostPhotoCard({super.key, required this.draftId, required this.image, required this.editable, required this.onChanged});
  final String draftId;
  final DraftImageOut? image;
  final bool editable;
  final Future<void> Function(Future<void> Function() action, String message) onChanged;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final photo = image?.status == 'attached' ? image : null;
    final api = ref.read(apiClientProvider);
    final muted = TextStyle(color: context.colors.textMuted, fontSize: AppFontSize.xs);
    return SectionCard(
      title: 'Photo',
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        if (photo != null) ...[
          ClipRRect(
            borderRadius: BorderRadius.circular(AppRadius.sm),
            child: Image.network(
              photo.thumbnailUrl ?? photo.imageUrl ?? '',
              height: 180,
              fit: BoxFit.cover,
              semanticLabel: photo.alt ?? photo.title ?? 'Post photo',
              errorBuilder: (_, _, _) => Container(
                height: 120,
                color: context.colors.surfaceMuted,
                alignment: Alignment.center,
                child: const Icon(Icons.image_not_supported_outlined),
              ),
            ),
          ),
          const SizedBox(height: AppSpacing.s2),
          Wrap(spacing: 6, runSpacing: 6, children: [
            const ToneChip(tone: Tone.success, label: 'Real photo', icon: Icons.check),
            ToneChip(tone: Tone.neutral, label: photo.selected == 'user' ? 'Chosen by you' : 'Picked automatically'),
            if (photo.requiresAttribution == true) const ToneChip(tone: Tone.info, label: 'Credit added to post'),
          ]),
          const SizedBox(height: AppSpacing.s2),
          Text(photo.credit ?? ''),
          Wrap(spacing: 4, children: [
            if (photo.pageUrl != null)
              TextButton(
                  onPressed: () => launchUrl(Uri.parse(photo.pageUrl!), mode: LaunchMode.externalApplication),
                  child: const Text('Photo page')),
            if (photo.licenseUrl != null)
              TextButton(
                  onPressed: () => launchUrl(Uri.parse(photo.licenseUrl!), mode: LaunchMode.externalApplication),
                  child: const Text('Licence')),
          ]),
        ] else
          Text(image?.reason ?? 'This post has no photo.'),
        const SizedBox(height: AppSpacing.s2),
        Text('Only real, openly licensed photos are used — never AI-generated images. '
            'Changing the photo creates a new revision that needs your approval again.', style: muted),
        if (editable) ...[
          const SizedBox(height: AppSpacing.s3),
          Wrap(spacing: 8, children: [
            OutlinedButton(
              onPressed: () async {
                final pick = await showModalBottomSheet<Map<String, dynamic>>(
                  context: context,
                  isScrollControlled: true,
                  showDragHandle: true,
                  builder: (_) => PhotoPicker(draftId: draftId),
                );
                if (pick != null) {
                  await onChanged(
                      () => api.put<Map<String, dynamic>>('/drafts/$draftId/image', data: {'provider': pick['provider'], 'id': pick['id']}),
                      'Photo updated. Approve the new revision before publishing.');
                }
              },
              child: Text(photo != null ? 'Change photo' : 'Find a photo'),
            ),
            if (photo != null)
              TextButton(
                onPressed: () async {
                  if (await confirmSheet(context, title: 'Remove the photo?',
                      body: 'The post will be text-only. This creates a new revision, so any approval must be given again.',
                      confirmLabel: 'Remove photo')) {
                    await onChanged(() => api.delete('/drafts/$draftId/image'),
                        'Photo removed. Approve the new revision before publishing.');
                  }
                },
                child: const Text('Remove'),
              ),
          ]),
        ],
      ]),
    );
  }
}

class PhotoPicker extends ConsumerStatefulWidget {
  const PhotoPicker({super.key, required this.draftId});
  final String draftId;
  @override
  ConsumerState<PhotoPicker> createState() => _PhotoPickerState();
}

class _PhotoPickerState extends ConsumerState<PhotoPicker> {
  final _query = TextEditingController();
  Map<String, dynamic>? _result;
  String? _error;
  bool _loading = false;

  @override
  void initState() {
    super.initState();
    _search();
  }

  Future<void> _search() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final q = _query.text.trim();
      final r = await ref.read(apiClientProvider)
          .get<Map<String, dynamic>>('/drafts/${widget.draftId}/image/options', query: q.isEmpty ? null : {'q': q});
      if (mounted) setState(() => _result = r);
    } catch (e) {
      if (mounted) setState(() => _error = errorText(e));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final options = ((_result?['options'] as List?) ?? const []).map((o) => Map<String, dynamic>.from(o as Map)).toList();
    final note = _result?['note'] as String?;
    return SafeArea(
      child: Padding(
        padding: EdgeInsets.fromLTRB(AppSpacing.s4, 0, AppSpacing.s4, MediaQuery.viewInsetsOf(context).bottom + AppSpacing.s4),
        child: SizedBox(
          height: MediaQuery.sizeOf(context).height * 0.75,
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Text('Choose a real photo', style: Theme.of(context).textTheme.titleLarge),
            const SizedBox(height: AppSpacing.s3),
            Row(children: [
              Expanded(
                child: TextField(
                  controller: _query,
                  textInputAction: TextInputAction.search,
                  onSubmitted: (_) => _search(),
                  decoration: InputDecoration(labelText: 'Search real photos', hintText: _result?['query'] as String?),
                ),
              ),
              const SizedBox(width: 8),
              FilledButton(onPressed: _loading ? null : _search, child: const Text('Search')),
            ]),
            if (note != null) Padding(padding: const EdgeInsets.only(top: 8), child: Text(note)),
            if (_error != null) Padding(padding: const EdgeInsets.only(top: 8), child: NoticeBox(text: _error!, tone: Tone.danger)),
            const SizedBox(height: AppSpacing.s3),
            Expanded(
              child: _loading && _result == null
                  ? const Center(child: CircularProgressIndicator())
                  : options.isEmpty
                      ? Center(child: Text('No real photos found for “${_result?['query'] ?? ''}”. Try other words.'))
                      : GridView.count(
                          crossAxisCount: 2,
                          mainAxisSpacing: 8,
                          crossAxisSpacing: 8,
                          childAspectRatio: 1.1,
                          children: [for (final o in options) _OptionTile(o)],
                        ),
            ),
          ]),
        ),
      ),
    );
  }
}

class _OptionTile extends StatelessWidget {
  const _OptionTile(this.o);
  final Map<String, dynamic> o;

  @override
  Widget build(BuildContext context) {
    final usable = o['usable'] == true;
    final title = (o['title'] as String?)?.isNotEmpty == true ? o['title'] as String : 'Untitled';
    return Semantics(
      button: true,
      enabled: usable,
      label: 'Use photo: $title${usable ? '' : ' (not allowed on this platform)'}',
      excludeSemantics: true,
      child: Opacity(
        opacity: usable ? 1 : 0.5,
        child: InkWell(
          onTap: usable ? () => Navigator.pop(context, o) : null,
          borderRadius: BorderRadius.circular(AppRadius.sm),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Expanded(
              child: ClipRRect(
                borderRadius: BorderRadius.circular(AppRadius.sm),
                child: Image.network(o['thumbnail_url'] as String? ?? '', width: double.infinity, fit: BoxFit.cover,
                    errorBuilder: (_, _, _) => Container(color: context.colors.surfaceMuted,
                        alignment: Alignment.center, child: const Icon(Icons.image_outlined))),
              ),
            ),
            Text(title, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: AppFontSize.xs)),
            Text('${o['source'] ?? ''}${o['requires_attribution'] == true ? ' · credit required' : ''}',
                maxLines: 1, overflow: TextOverflow.ellipsis,
                style: TextStyle(fontSize: AppFontSize.xs, color: context.colors.textMuted)),
          ]),
        ),
      ),
    );
  }
}
