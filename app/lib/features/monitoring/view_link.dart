import 'dart:async';
import 'dart:convert';

import 'live_api.dart';
import 'rtc_bridge.dart';

/// Carries the WebRTC set-up messages for one view session through the DEMPO server, in order, both ways.
class ViewLink {
  ViewLink({required this.api, required this.bridge, required this.sessionId, required this.side});

  final LiveApi api;
  final RtcBridge bridge;
  final String sessionId;
  final String side; // viewer | employee
  int _after = 0;
  Future<void> _queue = Future.value();
  String? lastError;

  /// Send a message from this browser. Messages go one after another, so the offer is never overtaken.
  void send(String json) {
    final msg = jsonDecode(json) as Map<String, dynamic>;
    _queue = _queue.then((_) => api.signal(sessionId, msg['type'] as String, msg['data'])).catchError((Object e) {
      lastError = e.toString();
    });
  }

  /// Wait until every message sent so far has reached the server.
  Future<void> flush() => _queue;

  /// Ask the server for the session and pass on anything new from the other side.
  /// [before] runs first, so the viewer can get its connection ready before the offer is read.
  Future<ViewSession> poll({void Function(ViewSession session)? before}) async {
    final session = await api.view(sessionId, after: _after);
    before?.call(session);
    for (final s in session.signals) {
      if (s.n > _after) _after = s.n;
      if (s.sender == side) continue;
      final error = await bridge.receive(sessionId, jsonEncode({'type': s.type, 'data': s.data}), send);
      if (error != null) lastError = error;
    }
    return session;
  }
}

String iceJson(ViewSession s) => jsonEncode(s.iceServers);
