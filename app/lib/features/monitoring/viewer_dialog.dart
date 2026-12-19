import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';
import 'package:web/web.dart' as web;

import '../../core/api_client.dart';
import '../../core/theme.dart';
import 'live_api.dart';
import 'video_view.dart';
import 'view_link.dart';
import 'view_share_controller.dart';

/// Ask to view an employee's screen or webcam and show it once they accept.
Future<void> showViewerDialog(BuildContext context, {required String employeeId, required String name, required String kind}) =>
    showDialog<void>(
      context: context,
      barrierDismissible: false,
      builder: (_) => ViewerDialog(employeeId: employeeId, name: name, kind: kind),
    );

class ViewerDialog extends ConsumerStatefulWidget {
  const ViewerDialog({super.key, required this.employeeId, required this.name, required this.kind});

  final String employeeId;
  final String name;
  final String kind; // screen | webcam

  @override
  ConsumerState<ViewerDialog> createState() => _ViewerDialogState();
}

class _ViewerDialogState extends ConsumerState<ViewerDialog> {
  ViewSession? _session;
  ViewLink? _link;
  web.HTMLVideoElement? _video;
  Timer? _timer;
  bool _watching = false;
  bool _closed = false;
  bool _polling = false;
  String? _error;
  String? _connection;

  String get _what => widget.kind == 'screen' ? 'screen' : 'webcam';

  @override
  void initState() {
    super.initState();
    _start();
  }

  Future<void> _start() async {
    try {
      final s = await ref.read(liveApiProvider).requestView(widget.employeeId, widget.kind);
      if (_closed) {
        unawaited(ref.read(liveApiProvider).end(s.id));
        return;
      }
      _link = ViewLink(api: ref.read(liveApiProvider), bridge: ref.read(rtcBridgeProvider), sessionId: s.id, side: 'viewer');
      setState(() => _session = s);
      _timer = Timer.periodic(const Duration(milliseconds: 1500), (_) => _poll());
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    }
  }

  Future<void> _poll() async {
    final link = _link;
    if (link == null || _polling || _closed) return;
    _polling = true;
    try {
      final s = await link.poll(before: (s) {
        if (!_watching && s.status == 'accepted' && _video != null) _beginWatching(s);
      });
      if (!mounted) return;
      setState(() {
        _session = s;
        if (link.lastError != null) _error = link.lastError;
      });
      if (!s.isOpen) {
        _timer?.cancel();
        ref.read(rtcBridgeProvider).close(s.id); // stop receiving; the last frame is cleared below
        _video?.srcObject = null;
        _connection = null;
      }
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      _polling = false;
    }
  }

  void _beginWatching(ViewSession s) {
    final error = ref.read(rtcBridgeProvider).watch(
          s.id,
          iceJson(s),
          _video!,
          onSignal: _link!.send,
          onState: (state) {
            if (mounted) setState(() => _connection = state);
          },
        );
    _watching = true;
    if (error != null) _error = error;
  }

  Future<void> _close() async {
    _closed = true;
    _timer?.cancel();
    final s = _session;
    if (s != null) {
      ref.read(rtcBridgeProvider).close(s.id);
      if (s.isOpen) unawaited(ref.read(liveApiProvider).end(s.id).catchError((_) {}));
    }
    if (mounted) Navigator.of(context).pop();
  }

  @override
  void dispose() {
    _timer?.cancel();
    final s = _session;
    if (!_closed && s != null) {
      ref.read(rtcBridgeProvider).close(s.id);
      if (s.isOpen) unawaited(ref.read(liveApiProvider).end(s.id).catchError((_) {}));
    }
    super.dispose();
  }

  String _statusText(ViewSession? s) {
    if (s == null) return _error == null ? 'Sending the request…' : 'The request could not be sent.';
    return switch (s.status) {
      'requested' => 'Waiting for ${widget.name} to accept${s.expiresIn == null ? '' : ' (${s.expiresIn} s left)'}…',
      'accepted' => switch (_connection) {
          'connected' => 'Live: ${widget.name}\'s $_what. ${widget.name} sees a "you are being viewed" bar.',
          'failed' => s.relay
              ? 'Could not connect to ${widget.name}\'s device, even through the relay. Check both internet connections and try again.'
              : 'Could not connect: the two networks do not allow a direct connection. A relay (TURN) server is needed. '
                  'Ask the administrator to set it up (Cloudflare TURN key).',
          'disconnected' => 'Connection lost, trying again…',
          _ => 'Accepted. Connecting…',
        },
      'declined' => switch (s.endedReason) {
          'not_supported' => widget.kind == 'screen'
              ? '${widget.name}\'s device cannot share its screen (phones and tablets cannot). Try View webcam.'
              : '${widget.name}\'s device cannot share its camera.',
          'permission_denied' => '${widget.name} did not allow it in the browser.',
          _ => '${widget.name} declined.',
        },
      'expired' => 'No answer. The request has expired.',
      _ => switch (s.endedReason) {
          'employee' => '${widget.name} stopped sharing.',
          'lost' => 'The connection was lost.',
          _ => 'The view has ended.',
        },
    };
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final s = _session;
    final live = s?.status == 'accepted';
    return AlertDialog(
      titlePadding: const EdgeInsets.fromLTRB(24, 20, 12, 0),
      title: Row(
        children: [
          Icon(widget.kind == 'screen' ? Icons.screen_share_outlined : Icons.videocam_outlined),
          const SizedBox(width: 10),
          Expanded(child: Text('${widget.name}: $_what')),
          IconButton(tooltip: 'Close', onPressed: _close, icon: const Icon(Icons.close_rounded)),
        ],
      ),
      content: SizedBox(
        width: 880,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(_statusText(s), style: TextStyle(color: live ? AppColors.accent : c.textSecondary, fontWeight: FontWeight.w600)),
            if (_error != null) ...[
              const SizedBox(height: 6),
              Text(_error!, style: const TextStyle(color: AppColors.danger)),
            ],
            const SizedBox(height: 12),
            AspectRatio(
              aspectRatio: 16 / 9,
              child: ClipRRect(
                borderRadius: BorderRadius.circular(AppRadius.lg),
                child: ColoredBox(
                  color: Colors.black,
                  child: Stack(
                    fit: StackFit.expand,
                    children: [
                      VideoView(onCreated: (v) => _video = v),
                      if (_connection != 'connected')
                        Center(
                          child: s != null && s.isOpen && _connection != 'failed'
                              ? const SizedBox(width: 30, height: 30, child: CircularProgressIndicator(strokeWidth: 2.5))
                              : const Icon(Icons.videocam_off_outlined, color: Colors.white54, size: 40),
                        ),
                    ],
                  ),
                ),
              ),
            ),
            const SizedBox(height: 10),
            Text(
              'The picture goes straight from ${widget.name}\'s browser to yours. Nothing is recorded. Every view is in the activity history.',
              style: TextStyle(color: c.textMuted, fontSize: 12),
            ),
          ],
        ),
      ),
      actions: [
        FilledButton.tonal(onPressed: _close, child: Text(s != null && s.isOpen ? 'Stop viewing' : 'Close')),
      ],
    );
  }
}
