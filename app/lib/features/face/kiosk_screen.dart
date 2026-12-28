import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import 'face_api.dart';
import 'face_camera.dart';

/// Kiosk mode: a tablet or PC at the door. It waits for a face, asks for a short action, then checks the
/// person in (or out if they are already in). Sign in on the kiosk device with a manager or HR account.
class KioskScreen extends ConsumerStatefulWidget {
  const KioskScreen({super.key});

  @override
  ConsumerState<KioskScreen> createState() => _KioskScreenState();
}

class _KioskScreenState extends ConsumerState<KioskScreen> {
  final _camera = GlobalKey<FaceCameraState>();
  bool _running = false;
  bool _disposed = false;
  String _status = 'Press Start to open the door camera';
  PunchResult? _result;
  String? _error;

  @override
  void dispose() {
    _disposed = true;
    super.dispose();
  }

  Future<void> _toggle() async {
    if (_running) {
      setState(() {
        _running = false;
        _status = 'Stopped';
      });
      return;
    }
    setState(() {
      _running = true;
      _error = null;
    });
    _loop();
  }

  bool get _live => !_disposed && _running;

  Future<void> _loop() async {
    final api = ref.read(faceApiProvider);
    while (_live) {
      final cam = _camera.currentState;
      if (cam == null || !cam.ready) {
        await Future<void>.delayed(const Duration(milliseconds: 500));
        continue;
      }
      try {
        setState(() {
          _result = null;
          _status = 'Step in front of the camera';
        });
        if (!await cam.waitForFace(const Duration(seconds: 10))) continue;
        if (!_live) break;
        final challenge = await api.kioskChallenge();
        final frames = await cam.capture(challenge.action, (s) {
          if (_live) setState(() => _status = s);
        });
        final punch = await api.kioskPunch(challenge.id, frames);
        if (!_live) break;
        setState(() {
          _result = punch;
          _error = null;
        });
        await Future<void>.delayed(const Duration(seconds: 5));
      } on FaceCameraException catch (e) {
        if (_live) setState(() => _status = e.message);
        await Future<void>.delayed(const Duration(seconds: 2));
      } on ApiException catch (e) {
        if (_live) setState(() => _error = e.message);
        await Future<void>.delayed(const Duration(seconds: 3));
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final r = _result;
    final ok = r != null && r.recognised;
    return Padding(
      padding: const EdgeInsets.all(24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          PageHeader(
            title: 'Check-in desk',
            subtitle: 'Face check-in for the door',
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
            child: Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 640),
                child: SingleChildScrollView(
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      ConstrainedBox(constraints: const BoxConstraints(maxWidth: 420), child: FaceCamera(key: _camera)),
                      const SizedBox(height: 18),
                      AnimatedContainer(
                        duration: AppMotion.fast,
                        width: double.infinity,
                        padding: const EdgeInsets.all(18),
                        decoration: BoxDecoration(
                          color: (r == null ? c.surface : (ok ? AppColors.accent : AppColors.warning).withValues(alpha: 0.16)),
                          borderRadius: BorderRadius.circular(AppRadius.lg),
                          border: Border.all(color: r == null ? c.border : (ok ? AppColors.accent : AppColors.warning)),
                        ),
                        child: Column(
                          children: [
                            if (r != null) ...[
                              Icon(ok ? Icons.check_circle_rounded : Icons.help_outline_rounded, size: 64, color: ok ? AppColors.accent : AppColors.warning),
                              const SizedBox(height: 8),
                              Text(r.message, textAlign: TextAlign.center, style: context.text.headlineSmall?.copyWith(fontWeight: FontWeight.w800)),
                              if (r.time != null) Padding(padding: const EdgeInsets.only(top: 6), child: Text('${r.action == 'check_in' ? 'Checked in' : 'Checked out'} at ${r.time}', style: context.text.titleMedium?.copyWith(color: c.textSecondary))),
                            ] else
                              Text(_status, textAlign: TextAlign.center, style: context.text.titleMedium?.copyWith(fontWeight: FontWeight.w600)),
                            if (_error != null) Padding(padding: const EdgeInsets.only(top: 8), child: Text(_error!, style: const TextStyle(color: AppColors.danger))),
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
