import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/providers.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import '../face/face_camera.dart';
import 'webcam_monitor.dart';

final webcamApiProvider = Provider<WebcamApi>((ref) => WebcamApi(ref.watch(apiClientProvider)));

class WebcamApi {
  WebcamApi(this._api);
  final ApiClient _api;

  Future<void> send(List<MinuteResult> results) =>
      _api.post('/monitoring/webcam-events', data: {'events': [for (final r in results) r.toJson()]});
}

/// Browser webcam mode: this device's own camera works out posture and activity, and only a short result per minute
/// goes to the server. The picture stays on the device and is always shown here, so you know it is on.
class WebcamScreen extends ConsumerStatefulWidget {
  const WebcamScreen({super.key});

  @override
  ConsumerState<WebcamScreen> createState() => _WebcamScreenState();
}

class _WebcamScreenState extends ConsumerState<WebcamScreen> {
  final _camera = GlobalKey<FaceCameraState>();
  final _monitor = WebcamMonitor();
  bool _running = false;
  bool _disposed = false;
  int _sent = 0;
  String _status = 'Press Start to begin';
  MinuteResult? _last;
  String? _error;

  bool get _live => !_disposed && _running;

  @override
  void dispose() {
    _disposed = true;
    final rest = _monitor.finish();
    if (rest != null) unawaited(_post(rest));
    super.dispose();
  }

  Future<void> _post(MinuteResult result) async {
    try {
      await ref.read(webcamApiProvider).send([result]);
      if (mounted) {
        setState(() {
          _sent++;
          _last = result;
          _error = null;
        });
      }
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    }
  }

  Future<void> _toggle() async {
    if (_running) {
      setState(() {
        _running = false;
        _status = 'Stopped';
      });
      final rest = _monitor.finish();
      if (rest != null) await _post(rest);
      return;
    }
    setState(() {
      _running = true;
      _error = null;
      _status = 'Starting…';
    });
    unawaited(_loop());
  }

  Future<void> _loop() async {
    while (_live) {
      final cam = _camera.currentState;
      if (cam == null || !cam.ready) {
        await Future<void>.delayed(const Duration(milliseconds: 500));
        continue;
      }
      try {
        final sample = await cam.sample();
        if (!_live) break;
        final done = _monitor.add(DateTime.now(), sample);
        setState(() => _status = sample.present ? 'You are at your desk' : 'No one in front of the camera');
        if (done != null) await _post(done);
      } on FaceCameraException catch (e) {
        if (_live) setState(() => _status = e.message);
      }
      await Future<void>.delayed(const Duration(seconds: 2));
    }
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final last = _last;
    return Padding(
      padding: const EdgeInsets.all(24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          PageHeader(
            title: 'Webcam mode',
            subtitle: 'Use this device\'s camera instead of an office camera',
            actions: [
              FilledButton.icon(
                onPressed: _toggle,
                icon: Icon(_running ? Icons.stop_rounded : Icons.play_arrow_rounded, size: 20),
                label: Text(_running ? 'Stop' : 'Start'),
              ),
            ],
          ),
          const SizedBox(height: 16),
          Expanded(
            child: SingleChildScrollView(
              child: Align(
                alignment: Alignment.topLeft,
                child: ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 520),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'Your camera is analysed on this device. No picture or video is sent or stored; only one short result '
                        'per minute (posture and activity) goes to the server, the same as an office camera. Keep this tab open while you work.',
                        style: TextStyle(color: c.textSecondary),
                      ),
                      const SizedBox(height: 16),
                      ConstrainedBox(constraints: const BoxConstraints(maxWidth: 360), child: FaceCamera(key: _camera)),
                      const SizedBox(height: 14),
                      Container(
                        width: double.infinity,
                        padding: const EdgeInsets.all(16),
                        decoration: BoxDecoration(
                          color: c.surface,
                          borderRadius: BorderRadius.circular(AppRadius.lg),
                          border: Border.all(color: c.border),
                        ),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(_status, style: context.text.titleMedium?.copyWith(fontWeight: FontWeight.w600)),
                            const SizedBox(height: 6),
                            Text(
                              last == null
                                  ? 'Results sent: $_sent'
                                  : 'Results sent: $_sent · last minute: ${last.activity}, posture ${last.posture}'
                                      '${last.reasons.isEmpty ? '' : ' (${last.reasons.join(', ')})'}',
                              style: TextStyle(color: c.textSecondary),
                            ),
                            if (_error != null)
                              Padding(
                                padding: const EdgeInsets.only(top: 8),
                                child: Text(_error!, style: const TextStyle(color: AppColors.danger)),
                              ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}
