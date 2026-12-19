import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/theme.dart';
import 'face_api.dart';
import 'face_camera.dart';

enum FaceMode { enrol, verify }

/// Opens the camera, asks for a short liveness action and sends the face codes.
/// Enrol returns `true`; verify returns the proof token that check-in and check-out accept. `null` means cancelled.
Future<Object?> showFaceDialog(BuildContext context, FaceMode mode) =>
    showDialog<Object?>(context: context, barrierDismissible: false, builder: (_) => FaceDialog(mode: mode));

class FaceDialog extends ConsumerStatefulWidget {
  const FaceDialog({super.key, required this.mode});

  final FaceMode mode;

  @override
  ConsumerState<FaceDialog> createState() => _FaceDialogState();
}

class _FaceDialogState extends ConsumerState<FaceDialog> {
  final _camera = GlobalKey<FaceCameraState>();
  String _status = 'Press Start and look at the camera';
  String? _error;
  bool _busy = false;

  Future<void> _start() async {
    final cam = _camera.currentState;
    if (cam == null || !cam.ready) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    final api = ref.read(faceApiProvider);
    try {
      final challenge = await api.challenge();
      final frames = await cam.capture(challenge.action, (s) {
        if (mounted) setState(() => _status = s);
      });
      setState(() => _status = 'Checking…');
      if (widget.mode == FaceMode.enrol) {
        await api.enrol(challenge.id, frames);
        if (mounted) Navigator.of(context).pop(true);
        return;
      }
      final result = await api.verify(challenge.id, frames);
      if (!mounted) return;
      if (result.matched) {
        Navigator.of(context).pop(result.token);
      } else {
        setState(() {
          _error = result.message;
          _status = 'Press Start to try again';
        });
      }
    } on FaceCameraException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final enrol = widget.mode == FaceMode.enrol;
    final c = context.colors;
    return AlertDialog(
      title: Text(enrol ? 'Register your face' : 'Check your face'),
      content: SizedBox(
        width: 460,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            FaceCamera(key: _camera),
            const SizedBox(height: 14),
            Text(_status, textAlign: TextAlign.center, style: context.text.titleSmall?.copyWith(fontWeight: FontWeight.w700)),
            if (_error != null) ...[
              const SizedBox(height: 8),
              Text(_error!, textAlign: TextAlign.center, style: const TextStyle(color: AppColors.danger)),
            ],
            const SizedBox(height: 10),
            Text(
              enrol
                  ? 'Your face is turned into a number code on this device. No photo or video is saved.'
                  : 'Only a number code of your face is sent. No photo or video is saved.',
              textAlign: TextAlign.center,
              style: TextStyle(color: c.textMuted, fontSize: 12),
            ),
          ],
        ),
      ),
      actions: [
        TextButton(onPressed: _busy ? null : () => Navigator.of(context).pop(), child: const Text('Cancel')),
        FilledButton.icon(
          onPressed: _busy ? null : _start,
          icon: _busy ? const SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2)) : const Icon(Icons.face_retouching_natural, size: 18),
          label: Text(_error == null ? 'Start' : 'Try again'),
        ),
      ],
    );
  }
}
