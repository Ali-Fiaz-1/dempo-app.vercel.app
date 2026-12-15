import 'dart:ui_web' as ui_web;

import 'package:material_ui/material_ui.dart';
import 'package:web/web.dart' as web;

int _videoCounter = 0;

/// An HTML video element inside Flutter: a WebRTC stream or a video file.
class VideoView extends StatefulWidget {
  const VideoView({super.key, this.src, this.onCreated, this.fit = 'contain'});

  /// A video file or stream address; leave empty for a WebRTC stream set through [onCreated].
  final String? src;
  final void Function(web.HTMLVideoElement video)? onCreated;

  /// CSS object-fit: 'contain' keeps the shape; 'fill' stretches so frame fractions match the box exactly.
  final String fit;

  @override
  State<VideoView> createState() => _VideoViewState();
}

class _VideoViewState extends State<VideoView> {
  late final String _type = 'dempo-live-video-${_videoCounter++}';
  late final web.HTMLVideoElement _video = web.HTMLVideoElement()
    ..autoplay = true
    ..muted = true
    ..controls = false
    ..style.width = '100%'
    ..style.height = '100%'
    ..style.background = '#000';

  @override
  void initState() {
    super.initState();
    _video
      ..style.objectFit = widget.fit
      ..setAttribute('playsinline', 'true');
    if (widget.src != null) {
      _video
        ..loop = true
        ..src = widget.src!;
    }
    ui_web.platformViewRegistry.registerViewFactory(_type, (int _) => _video);
    widget.onCreated?.call(_video);
  }

  @override
  void dispose() {
    _video
      ..pause()
      ..srcObject = null
      ..removeAttribute('src');
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => HtmlElementView(viewType: _type);
}
