import 'dart:typed_data';
import 'dart:ui' as ui;

import 'package:dempo_app/shared/photo_picker.dart';
import 'package:dempo_app/shared/widgets.dart';
import 'package:flutter_test/flutter_test.dart';

/// A plain wide picture (400 x 200) made in memory, so the test needs no files.
Future<Uint8List> _wide() async {
  final recorder = ui.PictureRecorder();
  ui.Canvas(recorder).drawRect(const ui.Rect.fromLTWH(0, 0, 400, 200), ui.Paint()..color = const ui.Color(0xFF3366CC));
  final image = await recorder.endRecording().toImage(400, 200);
  return (await image.toByteData(format: ui.ImageByteFormat.png))!.buffer.asUint8List();
}

void main() {
  testWidgets('a wide picture becomes a 256 px square PNG under the size limit', (tester) async {
    await tester.runAsync(() async {
      final png = await squarePhotoPng(await _wide());
      expect(png, isNotNull);
      final image = (await (await ui.instantiateImageCodec(png!)).getNextFrame()).image;
      expect((image.width, image.height), (256, 256));
      final url = await photoDataUrl(await _wide());
      expect(url, startsWith('data:image/png;base64,'));
    });
  });

  testWidgets('a file that is not a picture is refused, not a crash', (tester) async {
    await tester.runAsync(() async {
      expect(await photoDataUrl(Uint8List.fromList([1, 2, 3, 4])), isNull);
    });
  });

  test('server photo addresses point at the API host, other addresses stay as they are', () {
    expect(resolvePhotoUrl('/api/v1/photos/abc'), endsWith('/api/v1/photos/abc'));
    expect(resolvePhotoUrl('/api/v1/photos/abc'), startsWith('http'));
    expect(resolvePhotoUrl('https://i.pravatar.cc/300?u=ad'), 'https://i.pravatar.cc/300?u=ad');
  });
}
