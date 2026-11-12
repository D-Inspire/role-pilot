import 'dart:convert';
import 'dart:io';

import 'package:flutter/foundation.dart';
import 'package:path_provider/path_provider.dart';

/// Read-only cache for lists shown offline (MOB-007). Only non-sensitive list data is cached —
/// never CV text, cover letters or answers — and everything is wiped on sign-out (MOB-012).
/// State-changing actions always require a connection; nothing is queued offline.
/// Browsers have no app file system, so the web build keeps the cache in memory for the tab's lifetime.
class ReadCache {
  ReadCache({Future<Directory> Function()? dir, bool? inMemory})
      : _dir = dir ?? getApplicationSupportDirectory,
        _inMemory = inMemory ?? kIsWeb;
  final Future<Directory> Function() _dir;
  final bool _inMemory;
  final Map<String, String> _memory = {};

  static const cacheable = {'/dashboard', '/approvals/queue', '/topics', '/jobs', '/notifications', '/publishing/jobs'};

  Future<File> _file(String key) async {
    final d = Directory('${(await _dir()).path}/rp_cache');
    if (!await d.exists()) await d.create(recursive: true);
    return File('${d.path}/${base64Url.encode(utf8.encode(key))}.json');
  }

  Future<void> put(String key, Object? data) async {
    if (!cacheable.contains(key.split('?').first)) return;
    if (_inMemory) {
      _memory[key] = jsonEncode(data);
      return;
    }
    await (await _file(key)).writeAsString(jsonEncode(data));
  }

  Future<Object?> get(String key) async {
    if (_inMemory) {
      final hit = _memory[key];
      return hit == null ? null : jsonDecode(hit);
    }
    final f = await _file(key);
    if (!await f.exists()) return null;
    return jsonDecode(await f.readAsString());
  }

  Future<void> clear() async {
    _memory.clear();
    if (_inMemory) return;
    final d = Directory('${(await _dir()).path}/rp_cache');
    if (await d.exists()) await d.delete(recursive: true);
  }
}
