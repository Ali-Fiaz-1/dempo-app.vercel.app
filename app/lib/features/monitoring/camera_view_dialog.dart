import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/theme.dart';
import 'live_api.dart';
import 'video_view.dart';

Future<void> showCameraViewDialog(BuildContext context, CameraInfo camera) =>
    showDialog<void>(context: context, builder: (_) => CameraViewDialog(camera: camera));

/// Live view of an office camera (CAMR-07). Every view is logged with who watched and for how long.
class CameraViewDialog extends ConsumerStatefulWidget {
  const CameraViewDialog({super.key, required this.camera});

  final CameraInfo camera;

  @override
  ConsumerState<CameraViewDialog> createState() => _CameraViewDialogState();
}

class _CameraViewDialogState extends ConsumerState<CameraViewDialog> {
  LiveView? _view;
  String? _error;

  @override
  void initState() {
    super.initState();
    ref.read(liveApiProvider).startCameraView(widget.camera.id).then((v) {
      if (mounted) {
        setState(() => _view = v);
      } else {
        unawaited(ref.read(liveApiProvider).endCameraView(widget.camera.id, v.viewId).catchError((_) {}));
      }
    }).catchError((Object e) {
      if (mounted) setState(() => _error = friendlyError(e));
    });
  }

  @override
  void dispose() {
    final v = _view;
    if (v != null) unawaited(ref.read(liveApiProvider).endCameraView(widget.camera.id, v.viewId).catchError((_) {}));
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final v = _view;
    // A browser plays .m3u8 relay streams natively only in Safari; Chrome needs the relay's WebRTC page (Part 4.4).
    final playable = v != null && v.playbackUrl != null && (v.mode == 'simulated' || v.playbackUrl!.endsWith('.mp4'));
    return AlertDialog(
      title: Text('Live: ${widget.camera.name}'),
      content: SizedBox(
        width: 880,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            AspectRatio(
              aspectRatio: 16 / 9,
              child: ClipRRect(
                borderRadius: BorderRadius.circular(AppRadius.lg),
                child: ColoredBox(
                  color: Colors.black,
                  child: _error != null
                      ? _Note(icon: Icons.error_outline, text: _error!)
                      : v == null
                          ? const Center(child: CircularProgressIndicator())
                          : playable || (v.mode == 'relay' && v.playbackUrl != null)
                              ? VideoView(src: v.playbackUrl)
                              : _Note(icon: Icons.videocam_off_outlined, text: v.message ?? 'Live video is not available for this camera.'),
                ),
              ),
            ),
            const SizedBox(height: 10),
            Text('This view is logged: who watched, when and for how long.', style: TextStyle(color: c.textMuted, fontSize: 12)),
          ],
        ),
      ),
      actions: [FilledButton.tonal(onPressed: () => Navigator.pop(context), child: const Text('Close'))],
    );
  }
}

class _Note extends StatelessWidget {
  const _Note({required this.icon, required this.text});

  final IconData icon;
  final String text;

  @override
  Widget build(BuildContext context) => Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(icon, color: Colors.white70, size: 40),
              const SizedBox(height: 10),
              Text(text, textAlign: TextAlign.center, style: const TextStyle(color: Colors.white)),
            ],
          ),
        ),
      );
}
