import 'dart:js_interop';
import 'dart:ui_web' as ui_web;

import 'package:material_ui/material_ui.dart';
import 'package:web/web.dart' as web;

import '../../core/theme.dart';
import '../monitoring/webcam_monitor.dart';

@JS('DempoFace.safe.load')
external JSPromise<_Result> _load();

@JS('DempoFace.safe.start')
external JSPromise<_Result> _start(web.HTMLVideoElement video);

@JS('DempoFace.safe.wait')
external JSPromise<_Result> _wait(web.HTMLVideoElement video, JSNumber ms);

@JS('DempoFace.safe.capture')
external JSPromise<_Result> _capture(web.HTMLVideoElement video, JSString action, JSFunction onStatus);

@JS('DempoWebcam.sample')
external JSPromise<_Sample> _sample(web.HTMLVideoElement video);

@JS('DempoFace.stopCamera')
external void _stop(web.HTMLVideoElement video);

extension type _Result._(JSObject _) implements JSObject {
  external bool get ok;
  external String? get error;
  external bool? get found;
  external JSArray<JSArray<JSNumber>>? get frames;
}

extension type _Sample._(JSObject _) implements JSObject {
  external bool get ok;
  external String? get error;
  external bool get present;
  external double? get confidence;
  external double? get faceWidth;
  external double? get noseX;
  external double? get noseY;
  external double? get roll;
}

/// The camera could not be opened, or the person did not complete the check.
class FaceCameraException implements Exception {
  FaceCameraException(this.message);
  final String message;
  @override
  String toString() => message;
}

int _viewCounter = 0;

/// A live camera preview (mirrored, like a mirror) with an oval guide. The face is read on the device by
/// face-api.js; only the 128-number face codes go to the server.
class FaceCamera extends StatefulWidget {
  const FaceCamera({super.key});

  @override
  State<FaceCamera> createState() => FaceCameraState();
}

class FaceCameraState extends State<FaceCamera> {
  late final String _viewType = 'dempo-face-video-${_viewCounter++}';
  late final web.HTMLVideoElement _video = web.HTMLVideoElement()
    ..autoplay = true
    ..muted = true
    ..style.width = '100%'
    ..style.height = '100%'
    ..style.objectFit = 'cover'
    ..style.transform = 'scaleX(-1)';
  String? _error;
  bool _ready = false;
  bool _disposed = false;

  @override
  void initState() {
    super.initState();
    ui_web.platformViewRegistry.registerViewFactory(_viewType, (int _) => _video);
    _open();
  }

  Future<void> _open() async {
    final loaded = await _load().toDart;
    if (_disposed) return;
    if (!loaded.ok) return _fail(loaded.error);
    final started = await _start(_video).toDart;
    if (_disposed) {
      _stop(_video);
      return;
    }
    if (!started.ok) return _fail(started.error);
    setState(() => _ready = true);
  }

  void _fail(String? message) {
    if (mounted) setState(() => _error = message ?? 'The camera could not be started.');
  }

  bool get ready => _ready;

  /// True when a face appears in front of the camera within [timeout].
  Future<bool> waitForFace(Duration timeout) async {
    final r = await _wait(_video, timeout.inMilliseconds.toJS).toDart;
    if (!r.ok) throw FaceCameraException(r.error ?? 'Face detection failed.');
    return r.found ?? false;
  }

  /// One look at the camera for webcam mode: numbers only, never a picture.
  Future<WebcamSample> sample() async {
    final r = await _sample(_video).toDart;
    if (!r.ok) throw FaceCameraException(r.error ?? 'The camera check failed.');
    return WebcamSample(
      present: r.present,
      confidence: r.confidence ?? 0,
      faceWidth: r.faceWidth ?? 0,
      noseX: r.noseX ?? 0,
      noseY: r.noseY ?? 0,
      roll: r.roll ?? 0,
    );
  }

  /// Shows the challenge through [onStatus] and returns 3 – 8 face codes taken while the person does it.
  Future<List<List<double>>> capture(String action, void Function(String) onStatus) async {
    final r = await _capture(_video, action.toJS, ((JSString s) => onStatus(s.toDart)).toJS).toDart;
    if (!r.ok) throw FaceCameraException(r.error ?? 'The face check failed.');
    return [for (final frame in r.frames!.toDart) [for (final n in frame.toDart) n.toDartDouble]];
  }

  @override
  void dispose() {
    _disposed = true;
    _stop(_video);
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return AspectRatio(
      aspectRatio: 4 / 3,
      child: ClipRRect(
        borderRadius: BorderRadius.circular(AppRadius.lg),
        child: Container(
          color: Colors.black,
          child: Stack(
            fit: StackFit.expand,
            children: [
              if (_error == null) HtmlElementView(viewType: _viewType),
              if (_ready) const IgnorePointer(child: CustomPaint(painter: _OvalGuide())),
              if (_error != null)
                Center(
                  child: Padding(
                    padding: const EdgeInsets.all(20),
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        const Icon(Icons.videocam_off_outlined, color: AppColors.danger, size: 36),
                        const SizedBox(height: 10),
                        Text(_error!, textAlign: TextAlign.center, style: const TextStyle(color: Colors.white)),
                      ],
                    ),
                  ),
                )
              else if (!_ready)
                Center(
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      const SizedBox(width: 28, height: 28, child: CircularProgressIndicator(strokeWidth: 2.5)),
                      const SizedBox(height: 12),
                      Text('Starting the camera…', style: TextStyle(color: c.textSecondary)),
                    ],
                  ),
                ),
            ],
          ),
        ),
      ),
    );
  }
}

class _OvalGuide extends CustomPainter {
  const _OvalGuide();

  @override
  void paint(Canvas canvas, Size size) {
    final rect = Rect.fromCenter(center: size.center(Offset.zero), width: size.width * 0.42, height: size.height * 0.78);
    final shade = Path()
      ..addRect(Offset.zero & size)
      ..addOval(rect)
      ..fillType = PathFillType.evenOdd;
    canvas.drawPath(shade, Paint()..color = const Color(0x66000000));
    canvas.drawOval(rect, Paint()..style = PaintingStyle.stroke..strokeWidth = 2.5..color = Colors.white.withValues(alpha: 0.85));
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}
