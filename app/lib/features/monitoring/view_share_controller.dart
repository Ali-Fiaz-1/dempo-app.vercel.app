import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../auth/auth_controller.dart';
import 'live_api.dart';
import 'rtc_bridge.dart';
import 'view_link.dart';

final rtcBridgeProvider = Provider<RtcBridge>((ref) => RtcBridge());

/// What the employee's own app knows about people asking to view them.
class ShareState {
  const ShareState({this.requests = const [], this.active, this.error, this.busy = false, this.connection});

  final List<ViewSession> requests; // waiting for Accept or Decline
  final ViewSession? active; // the view that is live now
  final String? error;
  final bool busy;
  final String? connection; // WebRTC state: new, connecting, connected, disconnected, failed

  ShareState copy({List<ViewSession>? requests, ViewSession? active, bool clearActive = false, String? error, bool clearError = false, bool? busy, String? connection}) =>
      ShareState(
        requests: requests ?? this.requests,
        active: clearActive ? null : active ?? this.active,
        error: clearError ? null : error ?? this.error,
        busy: busy ?? this.busy,
        connection: clearActive ? null : connection ?? this.connection,
      );
}

/// Runs for the whole signed-in session (from the app shell), so a request is seen on every page.
/// Nothing is shared until the employee presses Accept and the browser's own permission prompt is answered.
class ViewShareController extends Notifier<ShareState> {
  static const idleEvery = Duration(seconds: 6);
  static const liveEvery = Duration(milliseconds: 1500);

  Timer? _timer;
  ViewLink? _link;
  bool _polling = false;

  late LiveApi _api;
  late RtcBridge _bridge;

  @override
  ShareState build() {
    final auth = ref.watch(authControllerProvider);
    _api = ref.watch(liveApiProvider);
    _bridge = ref.watch(rtcBridgeProvider);
    ref.onDispose(_shutdown);
    final watched = auth is Authenticated && auth.me.employeeId != null && !auth.me.needsMonitoringNotice;
    if (watched) _schedule(idleEvery, first: true);
    return const ShareState();
  }

  void _schedule(Duration every, {bool first = false}) {
    _timer?.cancel();
    if (first) Timer.run(tick);
    _timer = Timer.periodic(every, (_) => tick());
  }

  void _shutdown() {
    _timer?.cancel();
    _timer = null;
    final active = _link;
    if (active != null) _bridge.close(active.sessionId);
    _link = null;
  }

  /// One look at the server. Public for tests.
  Future<void> tick() async {
    if (_polling) return;
    _polling = true;
    try {
      final link = _link;
      if (link != null) {
        final session = await link.poll();
        if (!session.isOpen) {
          _finish(session.endedReason == 'viewer' ? '${session.viewerName ?? 'The viewer'} stopped viewing.' : null);
        } else {
          state = state.copy(active: session, error: link.lastError);
        }
      } else {
        final open = await _api.incoming();
        state = state.copy(requests: [for (final s in open) if (s.status == 'requested') s]);
      }
    } on ApiException catch (e) {
      if (e.statusCode == 404 && _link != null) _finish(null);
    } catch (_) {
      // no connection: try again at the next tick
    } finally {
      _polling = false;
    }
  }

  /// Employee pressed Accept. Ask the browser first (it needs the click), then tell the server, then connect.
  Future<void> accept(ViewSession request) async {
    if (state.busy || _link != null) return;
    state = state.copy(busy: true, clearError: true);
    final captureError = await _bridge.capture(request.id, request.kind);
    if (captureError != null) {
      // A device that cannot share, or a "no" in the browser's own prompt, answers the viewer at once.
      // Anything else (camera busy, ...) keeps the request open so the person can fix it and press Accept again.
      final answer = captureError.code == 'other' ? null : captureError.code;
      state = state.copy(
        busy: false,
        error: captureError.message,
        requests: answer == null ? null : [for (final r in state.requests) if (r.id != request.id) r],
      );
      if (answer != null) {
        try {
          await _api.decline(request.id, reason: answer);
        } catch (_) {
          // the request expires by itself
        }
      }
      return;
    }
    try {
      final session = await _api.accept(request.id);
      final link = ViewLink(api: _api, bridge: _bridge, sessionId: session.id, side: 'employee');
      _link = link;
      final shareError = await _bridge.share(
        session.id,
        iceJson(session),
        onSignal: link.send,
        onState: (s) => state = state.copy(connection: s),
        onEnded: () => unawaited(stop()),
      );
      if (shareError != null) {
        await stop(error: shareError);
        return;
      }
      state = state.copy(busy: false, active: session, requests: [for (final r in state.requests) if (r.id != request.id) r]);
      _schedule(liveEvery);
    } on ApiException catch (e) {
      _bridge.close(request.id);
      _link = null;
      state = state.copy(busy: false, error: e.message, requests: [for (final r in state.requests) if (r.id != request.id) r]);
    }
  }

  Future<void> decline(ViewSession request) async {
    state = state.copy(requests: [for (final r in state.requests) if (r.id != request.id) r]);
    try {
      await _api.decline(request.id);
    } on ApiException catch (e) {
      state = state.copy(error: e.message);
    }
  }

  /// Stop sharing. Always allowed.
  Future<void> stop({String? error}) async {
    final link = _link;
    if (link == null) return;
    _finish(error);
    try {
      await _api.end(link.sessionId);
    } catch (_) {
      // the server also closes a view that goes quiet
    }
  }

  void _finish(String? message) {
    final link = _link;
    if (link != null) _bridge.close(link.sessionId);
    _link = null;
    state = state.copy(clearActive: true, busy: false, error: message);
    _schedule(idleEvery);
  }

  void clearError() => state = state.copy(clearError: true);
}

final viewShareProvider = NotifierProvider<ViewShareController, ShareState>(ViewShareController.new);
