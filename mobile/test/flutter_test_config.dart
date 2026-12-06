import 'dart:async';
import 'dart:io';

import 'package:flutter/foundation.dart';
import 'package:flutter_test/flutter_test.dart';

/// Golden images are generated on Linux (the CI platform, pinned Flutter version; see
/// .github/workflows/update-goldens.yml). Windows and macOS smooth text and curved edges slightly differently
/// (measured ~2% of pixels on the gradient Home screen), so developer machines get a wider tolerance than CI.
/// Real regressions (colours, layout, missing widgets) change far more.
final goldenTolerance = Platform.isLinux ? 0.015 : 0.03;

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
