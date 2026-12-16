import 'rtc_bridge_stub.dart' if (dart.library.js_interop) 'rtc_bridge_web.dart';

/// Why the browser could not give the screen or camera.
class CaptureError {
  const CaptureError(this.code, this.message);

  final String code; // not_supported | permission_denied | other
  final String message;
}

/// The browser's WebRTC, behind a small interface so the view logic can be tested without a browser.
/// Each method that can fail returns an error message, or null when it worked.
abstract class RtcBridge {
  factory RtcBridge() => createRtcBridge();

  bool get supported;

  /// Employee: ask the browser for the screen or the camera. Call it straight from the Accept click.
  Future<CaptureError?> capture(String id, String kind);

  /// Employee: connect and make the offer. [onEnded] runs when the person stops sharing in the browser's own bar.
  Future<String?> share(
    String id,
    String iceJson, {
    required void Function(String json) onSignal,
    required void Function(String state) onState,
    required void Function() onEnded,
  });

  /// Viewer: show what arrives in [video] (an HTML video element).
  String? watch(String id, String iceJson, Object video, {required void Function(String json) onSignal, required void Function(String state) onState});

  /// A set-up message from the other side, as {type, data} JSON.
  Future<String?> receive(String id, String json, void Function(String json) onSignal);

  void close(String id);
}
