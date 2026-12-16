import 'dart:convert';

import 'package:dempo_app/core/models.dart';
import 'package:dempo_app/features/auth/auth_controller.dart';
import 'package:dempo_app/features/monitoring/live_api.dart';
import 'package:dempo_app/features/monitoring/live_states.dart';
import 'package:dempo_app/features/monitoring/rtc_bridge.dart';
import 'package:dempo_app/features/monitoring/view_link.dart';
import 'package:dempo_app/features/monitoring/view_share_controller.dart';
import 'package:dempo_app/features/monitoring/zone_geometry.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

Map<String, dynamic> session(String status, {List<Map<String, dynamic>> signals = const [], String kind = 'screen', String? reason}) => {
      'id': 's1',
      'kind': kind,
      'status': status,
      'viewer_id': 'u9',
      'viewer_name': 'Ali Manager',
      'employee_id': 'e1',
      'employee_name': 'Hira Javed',
      'employee_code': 'EMP-001',
      'created_at': '2026-12-16T05:00:00Z',
      'accepted_at': null,
      'ended_at': null,
      'ended_reason': reason,
      'expires_in': status == 'requested' ? 50 : null,
      'you_are': 'employee',
      'ice_servers': [
        {'urls': ['stun:stun.example.org:3478']},
      ],
      'signals': signals,
    };

/// The server, in memory: keeps the session status and the messages.
class FakeApi implements LiveApi {
  String state = 'requested';
  String? reason;
  final sent = <(String, Object?)>[];
  final fromViewer = <Map<String, dynamic>>[];
  int accepted = 0, declined = 0, ended = 0;
  String? declineReason;

  @override
  Future<List<ViewSession>> incoming() async => state == 'requested' || state == 'accepted' ? [ViewSession.fromJson(session(state))] : [];

  @override
  Future<ViewSession> view(String id, {int after = 0}) async =>
      ViewSession.fromJson(session(state, signals: [for (final s in fromViewer) if ((s['n'] as int) > after) s], reason: reason));

  @override
  Future<ViewSession> accept(String id) async {
    accepted++;
    state = 'accepted';
    return ViewSession.fromJson(session(state));
  }

  @override
  Future<ViewSession> decline(String id, {String reason = 'declined'}) async {
    declined++;
    declineReason = reason;
    state = 'declined';
    return ViewSession.fromJson(session(state));
  }

  @override
  Future<void> end(String id) async {
    ended++;
    state = 'ended';
  }

  @override
  Future<void> signal(String id, String type, Object? data) async {
    await Future<void>.delayed(Duration(milliseconds: type == 'offer' ? 20 : 1)); // the offer is slow on purpose
    sent.add((type, data));
  }

  @override
  dynamic noSuchMethod(Invocation invocation) => throw UnimplementedError('${invocation.memberName}');
}

/// The browser, pretend: records what it was asked to do.
class FakeBridge implements RtcBridge {
  CaptureError? captureError;
  final received = <String>[];
  final closed = <String>[];
  void Function()? endedByBrowser;

  @override
  bool get supported => true;

  @override
  Future<CaptureError?> capture(String id, String kind) async => captureError;

  @override
  Future<String?> share(String id, String iceJson,
      {required void Function(String json) onSignal, required void Function(String state) onState, required void Function() onEnded}) async {
    expect(jsonDecode(iceJson), isNotEmpty);
    endedByBrowser = onEnded;
    onSignal(jsonEncode({'type': 'offer', 'data': {'type': 'offer', 'sdp': 'v=0'}}));
    onSignal(jsonEncode({'type': 'candidate', 'data': {'candidate': 'c1'}}));
    onState('connecting');
    return null;
  }

  @override
  String? watch(String id, String iceJson, Object video,
          {required void Function(String json) onSignal, required void Function(String state) onState}) =>
      null;

  @override
  Future<String?> receive(String id, String json, void Function(String json) onSignal) async {
    received.add(json);
    return null;
  }

  @override
  void close(String id) => closed.add(id);
}

class SignedIn extends AuthController {
  @override
  AuthState build() => Authenticated(Me.fromJson({
        'id': 'u1',
        'email': 'employee@dempo.test',
        'full_name': 'Hira Javed',
        'employee_id': 'e1',
        'monitoring_accepted_at': '2026-12-01T00:00:00Z',
        'role': {'key': 'employee', 'name': 'Employee', 'scope': 'self', 'permissions': ['monitoring.self']},
      }));
}

void main() {
  group('zone geometry', () {
    const square = [(0.2, 0.2), (0.6, 0.2), (0.6, 0.6), (0.2, 0.6)];

    test('inside and outside a seat zone', () {
      expect(insidePolygon((0.4, 0.4), square), isTrue);
      expect(insidePolygon((0.7, 0.4), square), isFalse);
      expect(insidePolygon((0.1, 0.1), square), isFalse);
    });

    test('nearest corner uses pixels, not fractions', () {
      // 0.01 of a 1000 px wide frame is 10 px: inside a 16 px radius
      expect(nearestCorner((0.61, 0.2), square, radius: 16, scaleX: 1000, scaleY: 560), 1);
      expect(nearestCorner((0.65, 0.2), square, radius: 16, scaleX: 1000, scaleY: 560), isNull);
    });

    test('points are clamped and rounded for the API', () {
      expect(clampPoint((-0.2, 1.4)), (0.0, 1.0));
      expect(toApi([(0.123456, 1.2), (0.5, 0.5), (0.1, 0.9)]).first, [0.1235, 1.0]);
    });
  });

  test('live states have labels and the "since" text reads well', () {
    expect(liveState('working').$1, 'Working');
    expect(liveState('on_leave').$1, 'On leave');
    final now = DateTime(2026, 12, 16, 12);
    expect(sinceText(now.subtract(const Duration(minutes: 12)), now), 'for 12 min');
    expect(sinceText(now.subtract(const Duration(minutes: 125)), now), 'for 2 h 5 min');
    expect(sinceText(null, now), '');
  });

  test('a view link sends messages in order and passes on only the other side\'s', () async {
    final api = FakeApi()..state = 'accepted';
    final bridge = FakeBridge();
    final link = ViewLink(api: api, bridge: bridge, sessionId: 's1', side: 'employee');
    link.send(jsonEncode({'type': 'offer', 'data': 1}));
    link.send(jsonEncode({'type': 'candidate', 'data': 2}));
    await link.flush();
    expect(api.sent.map((s) => s.$1), ['offer', 'candidate']); // the slow offer was not overtaken

    api.fromViewer.addAll([
      {'n': 1, 'sender': 'employee', 'type': 'offer', 'data': 1},
      {'n': 2, 'sender': 'viewer', 'type': 'answer', 'data': {'sdp': 'a'}},
    ]);
    await link.poll();
    await link.poll(); // nothing new the second time
    expect(bridge.received, hasLength(1));
    expect(jsonDecode(bridge.received.single), {'type': 'answer', 'data': {'sdp': 'a'}});
  });

  group('share controller', () {
    late FakeApi api;
    late FakeBridge bridge;
    late ProviderContainer container;

    setUp(() {
      api = FakeApi();
      bridge = FakeBridge();
      container = ProviderContainer(overrides: [
        authControllerProvider.overrideWith(SignedIn.new),
        liveApiProvider.overrideWithValue(api),
        rtcBridgeProvider.overrideWithValue(bridge),
      ]);
    });

    tearDown(() => container.dispose());

    ViewShareController ctl() => container.read(viewShareProvider.notifier);
    ShareState state() => container.read(viewShareProvider);

    test('a request shows up, and nothing is shared before Accept', () async {
      await ctl().tick();
      expect(state().requests.single.viewerName, 'Ali Manager');
      expect(state().active, isNull);
      expect(api.accepted, 0);
      expect(api.sent, isEmpty);
    });

    test('accept: browser permission first, then the server, then the offer', () async {
      await ctl().tick();
      await ctl().accept(state().requests.single);
      expect(api.accepted, 1);
      expect(state().active?.status, 'accepted');
      expect(state().requests, isEmpty);
      await Future<void>.delayed(const Duration(milliseconds: 50));
      expect(api.sent.map((s) => s.$1), ['offer', 'candidate']);
    });

    test('if the browser permission is refused the server is not told yes', () async {
      bridge.captureError = const CaptureError('permission_denied', 'Permission was not given. Nothing is shared.');
      await ctl().tick();
      await ctl().accept(state().requests.single);
      expect(api.accepted, 0);
      expect(state().active, isNull);
      expect(state().error, contains('Nothing is shared'));
      expect(api.declineReason, 'permission_denied'); // the viewer is told at once, not left waiting
      expect(state().requests, isEmpty);
    });

    test('a phone that cannot share the screen tells the viewer at once', () async {
      bridge.captureError = const CaptureError('not_supported', 'This device cannot share its screen.');
      await ctl().tick();
      await ctl().accept(state().requests.single);
      expect(api.accepted, 0);
      expect(api.declineReason, 'not_supported');
    });

    test('another capture problem keeps the request so Accept can be tried again', () async {
      bridge.captureError = const CaptureError('other', 'The camera is used by another app.');
      await ctl().tick();
      await ctl().accept(state().requests.single);
      expect(api.declined, 0);
      expect(state().requests, hasLength(1));
    });

    test('Stop ends the view on the server and closes the connection', () async {
      await ctl().tick();
      await ctl().accept(state().requests.single);
      await ctl().stop();
      expect(api.ended, 1);
      expect(bridge.closed, ['s1']);
      expect(state().active, isNull);
    });

    test('stopping in the browser\'s own bar also ends it', () async {
      await ctl().tick();
      await ctl().accept(state().requests.single);
      bridge.endedByBrowser!();
      await Future<void>.delayed(Duration.zero);
      expect(api.ended, 1);
      expect(state().active, isNull);
    });

    test('when the viewer stops, the bar goes away', () async {
      await ctl().tick();
      await ctl().accept(state().requests.single);
      api
        ..state = 'ended'
        ..reason = 'viewer';
      await ctl().tick();
      expect(state().active, isNull);
      expect(state().error, contains('stopped viewing'));
      expect(bridge.closed, ['s1']);
    });

    test('decline', () async {
      await ctl().tick();
      await ctl().decline(state().requests.single);
      expect(api.declined, 1);
      expect(state().requests, isEmpty);
    });
  });
}
