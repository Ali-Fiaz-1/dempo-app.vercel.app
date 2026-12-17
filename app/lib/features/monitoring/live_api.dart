import 'dart:typed_data';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/providers.dart';

DateTime? _time(Object? v) => v is String ? DateTime.tryParse(v)?.toLocal() : null;

// ------------------------------------------------------------------ live status board

class LiveRow {
  LiveRow.fromJson(Map<String, dynamic> j)
      : employeeId = j['employee_id'] as String,
        code = j['employee_code'] as String,
        fullName = j['full_name'] as String,
        photoUrl = j['photo_url'] as String?,
        branchId = j['branch_id'] as String,
        branchName = j['branch_name'] as String,
        department = j['department'] as String?,
        state = j['state'] as String,
        source = j['source'] as String,
        since = _time(j['since']),
        lastSeenAt = _time(j['last_seen_at']),
        posture = j['posture'] as String?,
        checkIn = j['check_in_local'] as String?,
        checkOut = j['check_out_local'] as String?,
        breakMinutes = (j['break_minutes'] as num?)?.toInt() ?? 0;

  final String employeeId;
  final String code;
  final String fullName;
  final String? photoUrl;
  final String branchId;
  final String branchName;
  final String? department;
  final String state;
  final String source;
  final DateTime? since;
  final DateTime? lastSeenAt;
  final String? posture;
  final String? checkIn;
  final String? checkOut;
  final int breakMinutes;
}

class LiveStatus {
  LiveStatus.fromJson(Map<String, dynamic> j)
      : generatedAt = _time(j['generated_at']) ?? DateTime.now(),
        refreshSeconds = (j['refresh_seconds'] as num?)?.toInt() ?? 10,
        totals = {for (final e in (j['totals'] as Map).entries) e.key as String: (e.value as num).toInt()},
        rows = [for (final r in j['rows'] as List) LiveRow.fromJson(r as Map<String, dynamic>)];

  final DateTime generatedAt;
  final int refreshSeconds;
  final Map<String, int> totals;
  final List<LiveRow> rows;
}

class BranchCount {
  BranchCount.fromJson(Map<String, dynamic> j)
      : branchId = j['branch_id'] as String,
        branchName = j['branch_name'] as String,
        entered = (j['entered'] as num).toInt(),
        exited = (j['exited'] as num).toInt(),
        inside = (j['inside'] as num).toInt(),
        lastUpdate = _time(j['last_update']);

  final String branchId;
  final String branchName;
  final int entered;
  final int exited;
  final int inside;
  final DateTime? lastUpdate;
}

// ------------------------------------------------------------------ cameras and zones

class ZoneEmployee {
  const ZoneEmployee({required this.id, required this.code, required this.fullName});

  ZoneEmployee.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        code = j['employee_code'] as String,
        fullName = j['full_name'] as String;

  final String id;
  final String code;
  final String fullName;
}

class CameraZone {
  CameraZone({required this.id, required this.name, required this.type, required this.points, this.employee});

  CameraZone.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        name = j['name'] as String,
        type = j['zone_type'] as String,
        points = [
          for (final p in j['polygon'] as List) (((p as List)[0] as num).toDouble(), (p[1] as num).toDouble()),
        ],
        employee = j['employee'] == null ? null : ZoneEmployee.fromJson(j['employee'] as Map<String, dynamic>);

  final String id;
  final String name;
  final String type; // work_seat | entry_exit | restricted
  final List<(double, double)> points; // fractions of the frame, 0 to 1
  final ZoneEmployee? employee;
}

class CameraInfo {
  CameraInfo.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        branchId = j['branch_id'] as String,
        name = j['name'] as String,
        sourceType = j['source_type'] as String,
        streamUrl = j['stream_url'] as String?,
        simulatedSource = j['simulated_source'] as String?,
        frameInterval = (j['frame_interval_seconds'] as num).toInt(),
        status = j['status'] as String,
        lastSeenAt = _time(j['last_seen_at']),
        lastFps = (j['last_fps'] as num?)?.toDouble(),
        lastTestAt = _time(j['last_test_at']),
        lastTestMessage = j['last_test_message'] as String?,
        isActive = j['is_active'] as bool,
        zoneCount = (j['zone_count'] as num?)?.toInt() ?? 0,
        zones = [for (final z in (j['zones'] as List? ?? const [])) CameraZone.fromJson(z as Map<String, dynamic>)];

  final String id;
  final String branchId;
  final String name;
  final String sourceType; // rtsp | simulated | webcam
  final String? streamUrl;
  final String? simulatedSource;
  final int frameInterval;
  final String status; // online | degraded | offline
  final DateTime? lastSeenAt;
  final double? lastFps;
  final DateTime? lastTestAt;
  final String? lastTestMessage;
  final bool isActive;
  final int zoneCount;
  final List<CameraZone> zones;

  bool get isWebcam => sourceType == 'webcam';
}

class LiveView {
  LiveView.fromJson(Map<String, dynamic> j)
      : viewId = j['view_id'] as String,
        mode = j['mode'] as String,
        playbackUrl = j['playback_url'] as String?,
        message = j['message'] as String?;

  final String viewId;
  final String mode; // simulated | relay | unavailable
  final String? playbackUrl;
  final String? message;
}

// ------------------------------------------------------------------ screen and webcam viewing

class RtcSignal {
  RtcSignal.fromJson(Map<String, dynamic> j)
      : n = (j['n'] as num).toInt(),
        sender = j['sender'] as String,
        type = j['type'] as String,
        data = j['data'];

  final int n;
  final String sender; // viewer | employee
  final String type; // offer | answer | candidate
  final Object? data;
}

class ViewSession {
  ViewSession.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        kind = j['kind'] as String,
        status = j['status'] as String,
        viewerName = j['viewer_name'] as String?,
        employeeId = j['employee_id'] as String,
        employeeName = j['employee_name'] as String,
        endedReason = j['ended_reason'] as String?,
        expiresIn = (j['expires_in'] as num?)?.toInt(),
        relay = j['relay'] as bool? ?? false,
        youAre = j['you_are'] as String,
        iceServers = [for (final s in j['ice_servers'] as List? ?? const []) Map<String, dynamic>.from(s as Map)],
        signals = [for (final s in j['signals'] as List? ?? const []) RtcSignal.fromJson(s as Map<String, dynamic>)];

  final String id;
  final String kind; // screen | webcam
  final String status; // requested | accepted | declined | ended | expired
  final String? viewerName;
  final String employeeId;
  final String employeeName;
  final String? endedReason;
  final int? expiresIn;
  final bool relay; // the server has a TURN relay for strict networks
  final String youAre;
  final List<Map<String, dynamic>> iceServers;
  final List<RtcSignal> signals;

  bool get isOpen => status == 'requested' || status == 'accepted';
  String get what => kind == 'screen' ? 'screen' : 'webcam';
}

class ViewHistoryRow {
  ViewHistoryRow.fromJson(Map<String, dynamic> j)
      : kind = j['kind'] as String,
        status = j['status'] as String,
        viewerName = j['viewer_name'] as String?,
        createdAt = _time(j['created_at']) ?? DateTime.now(),
        durationSeconds = (j['duration_seconds'] as num?)?.toInt();

  final String kind;
  final String status;
  final String? viewerName;
  final DateTime createdAt;
  final int? durationSeconds;
}

final liveApiProvider = Provider<LiveApi>((ref) => LiveApi(ref.watch(apiClientProvider)));

class LiveApi {
  LiveApi(this._api);
  final ApiClient _api;

  Future<LiveStatus> status({String? branchId, String? state}) async =>
      LiveStatus.fromJson(await _api.get('/live/status', query: {'branch_id': branchId, 'state': state}) as Map<String, dynamic>);

  Future<List<BranchCount>> headcount() async {
    final data = await _api.get('/headcount') as Map<String, dynamic>;
    return [for (final b in data['branches'] as List) BranchCount.fromJson(b as Map<String, dynamic>)];
  }

  // cameras
  Future<List<CameraInfo>> cameras({String? branchId}) async =>
      [for (final c in await _api.get('/cameras', query: {'branch_id': branchId}) as List) CameraInfo.fromJson(c as Map<String, dynamic>)];

  Future<CameraInfo> camera(String id) async => CameraInfo.fromJson(await _api.get('/cameras/$id') as Map<String, dynamic>);

  Future<CameraInfo> createCamera(Map<String, dynamic> body) async =>
      CameraInfo.fromJson(await _api.post('/cameras', data: body) as Map<String, dynamic>);

  Future<CameraInfo> updateCamera(String id, Map<String, dynamic> body) async =>
      CameraInfo.fromJson(await _api.patch('/cameras/$id', data: body) as Map<String, dynamic>);

  Future<void> deleteCamera(String id) => _api.delete('/cameras/$id');

  Future<String> testCamera(String id) async => (await _api.post('/cameras/$id/test') as Map<String, dynamic>)['message'] as String;

  Future<void> createZone(String cameraId, Map<String, dynamic> body) => _api.post('/cameras/$cameraId/zones', data: body);

  Future<void> updateZone(String zoneId, Map<String, dynamic> body) => _api.patch('/cameras/zones/$zoneId', data: body);

  Future<void> deleteZone(String zoneId) => _api.delete('/cameras/zones/$zoneId');

  Future<LiveView> startCameraView(String cameraId) async =>
      LiveView.fromJson(await _api.post('/cameras/$cameraId/live-view') as Map<String, dynamic>);

  /// Asks the office AI program for one picture of an IP camera (to draw zones on); it arrives within about 30 seconds.
  Future<void> requestSnapshot(String cameraId) => _api.post('/cameras/$cameraId/snapshot/request');

  /// The kept picture, or null when there is none yet.
  Future<Uint8List?> snapshot(String cameraId) async {
    try {
      return Uint8List.fromList(await _api.download('/cameras/$cameraId/snapshot'));
    } on ApiException catch (e) {
      if (e.statusCode == 404) return null;
      rethrow;
    }
  }

  Future<void> endCameraView(String cameraId, String viewId) => _api.post('/cameras/$cameraId/live-view/$viewId/end');

  // screen and webcam viewing
  Future<ViewSession> requestView(String employeeId, String kind) async =>
      ViewSession.fromJson(await _api.post('/view-sessions', data: {'employee_id': employeeId, 'kind': kind}) as Map<String, dynamic>);

  Future<List<ViewSession>> incoming() async =>
      [for (final s in await _api.get('/view-sessions/incoming') as List) ViewSession.fromJson(s as Map<String, dynamic>)];

  Future<ViewSession> view(String id, {int after = 0}) async =>
      ViewSession.fromJson(await _api.get('/view-sessions/$id', query: {'after': after}) as Map<String, dynamic>);

  Future<ViewSession> accept(String id) async => ViewSession.fromJson(await _api.post('/view-sessions/$id/accept') as Map<String, dynamic>);

  /// [reason]: declined (said no), not_supported (the device cannot share), permission_denied (the browser prompt was refused).
  Future<ViewSession> decline(String id, {String reason = 'declined'}) async =>
      ViewSession.fromJson(await _api.post('/view-sessions/$id/decline', data: {'reason': reason}) as Map<String, dynamic>);

  Future<void> end(String id) => _api.post('/view-sessions/$id/end');

  Future<void> signal(String id, String type, Object? data) => _api.post('/view-sessions/$id/signal', data: {'type': type, 'data': data});

  Future<List<ViewHistoryRow>> history() async =>
      [for (final s in await _api.get('/view-sessions/mine') as List) ViewHistoryRow.fromJson(s as Map<String, dynamic>)];
}
