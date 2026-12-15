import 'dart:js_interop';
import 'dart:typed_data';

import 'package:web/web.dart' as web;

/// Hands bytes to the browser as a download.
void saveFile(String fileName, List<int> bytes, {String mime = 'application/octet-stream'}) {
  final blob = web.Blob([Uint8List.fromList(bytes).toJS].toJS, web.BlobPropertyBag(type: mime));
  final url = web.URL.createObjectURL(blob);
  final link = web.HTMLAnchorElement()
    ..href = url
    ..download = fileName;
  link.click();
  web.URL.revokeObjectURL(url);
}
