import 'dart:convert';
import 'dart:typed_data';
import 'dart:ui' as ui;

import 'package:file_picker/file_picker.dart';

/// Largest picture the server takes (300 KB).
const maxPhotoBytes = 300 * 1024;

/// Crops the picture to a centred square and shrinks it to [size] pixels, as PNG. Returns null if it is not a picture.
Future<Uint8List?> squarePhotoPng(Uint8List bytes, {int size = 256}) async {
  try {
    final codec = await ui.instantiateImageCodec(bytes);
    final image = (await codec.getNextFrame()).image;
    final side = image.width < image.height ? image.width : image.height;
    final source = ui.Rect.fromLTWH((image.width - side) / 2, (image.height - side) / 2, side.toDouble(), side.toDouble());
    final recorder = ui.PictureRecorder();
    ui.Canvas(recorder).drawImageRect(
      image,
      source,
      ui.Rect.fromLTWH(0, 0, size.toDouble(), size.toDouble()),
      ui.Paint()..filterQuality = ui.FilterQuality.high,
    );
    final small = await recorder.endRecording().toImage(size, size);
    final data = await small.toByteData(format: ui.ImageByteFormat.png);
    image.dispose();
    small.dispose();
    return data?.buffer.asUint8List();
  } catch (_) {
    return null;
  }
}

/// A PNG data URL the server accepts, or null when the picture cannot be made small enough.
Future<String?> photoDataUrl(Uint8List picked) async {
  for (final size in const [256, 192, 128]) {
    final png = await squarePhotoPng(picked, size: size);
    if (png == null) return null;
    if (png.length <= maxPhotoBytes) return 'data:image/png;base64,${base64Encode(png)}';
  }
  return null;
}

/// Lets the person choose a picture file. Returns the data URL to send, or null if they cancelled.
/// Throws a [FormatException] with a message to show when the file is not a usable picture.
Future<String?> pickPhoto() async {
  final picked = await FilePicker.pickFiles(type: FileType.custom, allowedExtensions: ['png', 'jpg', 'jpeg', 'webp']);
  final file = picked.firstOrNull;
  if (file == null) return null;
  final bytes = await file.readAsBytes();
  final url = await photoDataUrl(bytes);
  if (url == null) throw const FormatException('That file is not a picture we can use. Choose a PNG, JPG or WebP image.');
  return url;
}
