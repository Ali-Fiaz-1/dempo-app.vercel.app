import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/models.dart';
import '../../core/providers.dart';
import '../attendance/attendance_api.dart' show isoDate;

const leaveTypes = ['annual', 'sick', 'casual'];

String leaveTypeLabel(String t) => switch (t) {
      'annual' => 'Annual',
      'sick' => 'Sick',
      'casual' => 'Casual',
      _ => t,
    };

class LeaveBalance {
  LeaveBalance.fromJson(Map<String, dynamic> j)
      : type = j['leave_type'] as String,
        quota = j['quota'] as int,
        used = j['used'] as int,
        pending = j['pending'] as int,
        remaining = j['remaining'] as int;

  final String type;
  final int quota;
  final int used;
  final int pending;
  final int remaining;
}

class LeaveRequest {
  LeaveRequest.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        employeeName = (j['employee'] as Map)['full_name'] as String,
        employeeCode = (j['employee'] as Map)['employee_code'] as String,
        type = j['leave_type'] as String,
        start = DateTime.parse(j['start_date'] as String),
        end = DateTime.parse(j['end_date'] as String),
        days = j['days'] as int,
        reason = j['reason'] as String?,
        status = j['status'] as String,
        decidedBy = (j['decided_by'] as Map?)?['full_name'] as String?,
        comment = j['decision_comment'] as String?;

  final String id;
  final String employeeName;
  final String employeeCode;
  final String type;
  final DateTime start;
  final DateTime end;
  final int days;
  final String? reason;
  final String status; // pending | approved | rejected | cancelled
  final String? decidedBy;
  final String? comment;
}

class LeaveApi {
  LeaveApi(this._api);

  final ApiClient _api;

  Future<List<LeaveBalance>> balance() async =>
      ((await _api.get('/leave/balance') as Map<String, dynamic>)['balances'] as List).map((e) => LeaveBalance.fromJson(e as Map<String, dynamic>)).toList();

  Future<PageResult<LeaveRequest>> requests({String? status, int page = 1, int? year}) async {
    final d = await _api.get('/leave/requests', query: {'status': status, 'page': page, 'page_size': 25, 'year': year}) as Map<String, dynamic>;
    return PageResult(
      items: (d['items'] as List).map((e) => LeaveRequest.fromJson(e as Map<String, dynamic>)).toList(),
      total: d['total'] as int,
      page: d['page'] as int,
      pageSize: d['page_size'] as int,
    );
  }

  Future<void> create({required String type, required DateTime start, required DateTime end, String? reason}) => _api.post('/leave/requests', data: {
        'leave_type': type,
        'start_date': isoDate(start),
        'end_date': isoDate(end),
        'reason': (reason ?? '').isEmpty ? null : reason,
      });

  Future<void> approve(String id, {String? comment}) => _api.post('/leave/requests/$id/approve', data: {'comment': comment});

  Future<void> reject(String id, String comment) => _api.post('/leave/requests/$id/reject', data: {'comment': comment});

  Future<void> cancel(String id) => _api.post('/leave/requests/$id/cancel');

  Future<Map<String, int>> policy() async =>
      {for (final e in (await _api.get('/leave/policy')) as List) (e as Map)['leave_type'] as String: e['yearly_days'] as int};

  Future<void> savePolicy(Map<String, int>? days) => _api.put('/leave/policy', data: {
        'policies': [for (final e in days!.entries) {'leave_type': e.key, 'yearly_days': e.value}],
      });
}

final leaveApiProvider = Provider<LeaveApi>((ref) => LeaveApi(ref.watch(apiClientProvider)));
