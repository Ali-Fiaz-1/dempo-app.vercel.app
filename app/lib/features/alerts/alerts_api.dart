import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/providers.dart';
import '../../core/theme.dart';
import '../attendance/attendance_api.dart' show isoDate;

/// Alert types (ALRT-02 to ALRT-06) with the words shown to people.
const alertKinds = {
  'inactivity': 'Inactivity',
  'bad_posture': 'Bad posture',
  'score_drop': 'Score drop',
  'camera_offline': 'Camera offline',
  'restricted_zone': 'Restricted area',
  'late': 'Late arrival',
  'face_mismatch': 'Face mismatch',
  'face_duplicate': 'Register faces conflict',
  'overwork': 'Overwork',
};

const alertSeverities = {'critical': 'Critical', 'high': 'High', 'medium': 'Medium', 'low': 'Low'};

Color severityColor(String? severity) => switch (severity) {
      'critical' => AppColors.danger,
      'high' => const Color(0xFFFF7A45),
      'medium' => AppColors.warning,
      _ => AppColors.info,
    };

IconData alertIcon(String kind) => switch (kind) {
      'inactivity' => Icons.hotel_class_outlined,
      'bad_posture' => Icons.accessibility_new_rounded,
      'score_drop' => Icons.trending_down_rounded,
      'camera_offline' => Icons.videocam_off_outlined,
      'restricted_zone' => Icons.block_rounded,
      'late' => Icons.schedule_rounded,
      'face_mismatch' || 'face_duplicate' => Icons.face_retouching_off_outlined,
      'overwork' => Icons.nights_stay_outlined,
      _ => Icons.notifications_active_outlined,
    };

class AppAlert {
  AppAlert.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        kind = j['kind'] as String,
        kindLabel = j['kind_label'] as String,
        severity = j['severity'] as String,
        title = j['title'] as String,
        body = j['body'] as String?,
        employeeId = j['employee_id'] as String?,
        employeeName = j['employee_name'] as String?,
        branchName = j['branch_name'] as String?,
        link = j['link'] as String?,
        triggeredAt = DateTime.parse(j['triggered_at'] as String).toLocal(),
        acknowledgedAt = j['acknowledged_at'] == null ? null : DateTime.parse(j['acknowledged_at'] as String).toLocal(),
        acknowledgedBy = j['acknowledged_by_name'] as String?;

  final String id;
  final String kind;
  final String kindLabel;
  final String severity;
  final String title;
  final String? body;
  final String? employeeId;
  final String? employeeName;
  final String? branchName;
  final String? link;
  final DateTime triggeredAt;
  final DateTime? acknowledgedAt;
  final String? acknowledgedBy;

  bool get acknowledged => acknowledgedAt != null;
}

class AlertPage {
  AlertPage(this.items, this.total);

  final List<AppAlert> items;
  final int total;
}

class AlertSummary {
  AlertSummary.fromJson(Map<String, dynamic> j)
      : open = j['open'] as int,
        criticalOpen = j['critical_open'] as int,
        byKind = (j['by_kind'] as Map).cast<String, int>();

  final int open;
  final int criticalOpen;
  final Map<String, int> byKind;
}

class AlertsApi {
  AlertsApi(this._api);

  final ApiClient _api;

  Future<AlertPage> history({
    String? kind,
    String? severity,
    String? employeeId,
    bool? acknowledged,
    DateTimeRange? range,
    int page = 1,
  }) async {
    final data = await _api.get('/alerts', query: {
      'kind': ?kind,
      'severity': ?severity,
      'employee_id': ?employeeId,
      'acknowledged': ?acknowledged,
      if (range != null) 'from': isoDate(range.start),
      if (range != null) 'to': isoDate(range.end),
      'page': page,
      'page_size': 25,
    }) as Map<String, dynamic>;
    return AlertPage((data['items'] as List).map((e) => AppAlert.fromJson(e as Map<String, dynamic>)).toList(), data['total'] as int);
  }

  Future<AlertSummary> summary() async => AlertSummary.fromJson(await _api.get('/alerts/summary') as Map<String, dynamic>);

  /// The public key for Web Push, or null when the server has push switched off.
  Future<String?> pushKey() async {
    final data = await _api.get('/push/public-key') as Map<String, dynamic>;
    return data['enabled'] == true ? data['public_key'] as String? : null;
  }

  Future<void> pushSubscribe(Map<String, dynamic> subscription) => _api.post('/push/subscribe', data: subscription);

  Future<void> pushUnsubscribe(String endpoint) => _api.post('/push/unsubscribe', data: {'endpoint': endpoint});

  Future<AppAlert> acknowledge(String id) async => AppAlert.fromJson(await _api.post('/alerts/$id/acknowledge') as Map<String, dynamic>);
}

final alertsApiProvider = Provider<AlertsApi>((ref) => AlertsApi(ref.watch(apiClientProvider)));
