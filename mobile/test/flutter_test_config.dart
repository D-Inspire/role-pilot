import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter_test/flutter_test.dart';

/// Golden images are generated on Linux (the CI platform, pinned Flutter version). Windows and macOS
/// smooth text slightly differently (measured up to ~0.9% of pixels), so a small tolerance lets the same
/// goldens pass on developer machines. Real regressions (colours, layout, missing widgets) change far more.
const goldenTolerance = 0.015;

Future<void> testExecutable(FutureOr<void> Function() testMain) async {
  final current = goldenFileComparator;
  if (current is LocalFileComparator) {
    goldenFileComparator = TolerantGoldenComparator(current.basedir.resolve('flutter_test_config.dart'));
  }
  await testMain();
}

class TolerantGoldenComparator extends LocalFileComparator {
  TolerantGoldenComparator(super.testFile);

  @override
  Future<bool> compare(Uint8List imageBytes, Uri golden) async {
    final result = await GoldenFileComparator.compareLists(imageBytes, await getGoldenBytes(golden));
    if (result.passed || result.diffPercent <= goldenTolerance) return true;
    throw FlutterError(await generateFailureOutput(result, golden, basedir));
  }
}
