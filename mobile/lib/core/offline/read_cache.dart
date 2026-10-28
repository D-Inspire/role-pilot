import 'dart:convert';
import 'dart:io';

import 'package:path_provider/path_provider.dart';

/// Read-only cache for lists shown offline (MOB-007). Only non-sensitive list data is cached —
/// never CV text, cover letters or answers — and everything is wiped on sign-out (MOB-012).
/// State-changing actions always require a connection; nothing is queued offline.
class ReadCache {
  ReadCache({Future<Directory> Function()? dir}) : _dir = dir ?? getApplicationSupportDirectory;
  final Future<Directory> Function() _dir;

  static const cacheable = {'/dashboard', '/approvals/queue', '/topics', '/jobs', '/notifications', '/publishing/jobs'};

  Future<File> _file(String key) async {
    final d = Directory('${(await _dir()).path}/rp_cache');
    if (!await d.exists()) await d.create(recursive: true);
    return File('${d.path}/${base64Url.encode(utf8.encode(key))}.json');
  }

  Future<void> put(String key, Object? data) async {
    if (!cacheable.contains(key.split('?').first)) return;
    await (await _file(key)).writeAsString(jsonEncode(data));
  }

  Future<Object?> get(String key) async {
    final f = await _file(key);
    if (!await f.exists()) return null;
    return jsonDecode(await f.readAsString());
  }

  Future<void> clear() async {
    final d = Directory('${(await _dir()).path}/rp_cache');
    if (await d.exists()) await d.delete(recursive: true);
  }
}
