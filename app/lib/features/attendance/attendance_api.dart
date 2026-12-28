import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';

import '../../core/api_client.dart';
import '../../core/models.dart';
import '../../core/providers.dart';

String isoDate(DateTime d) => DateFormat('yyyy-MM-dd').format(d);

String minutesText(int minutes) {
  if (minutes <= 0) return '0m';
  final h = minutes ~/ 60;
  final m = minutes % 60;
  return h == 0 ? '${m}m' : (m == 0 ? '${h}h' : '${h}h ${m}m');
}

class ShiftInfo {
  ShiftInfo.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        name = j['name'] as String,
        start = (j['start_time'] as String).substring(0, 5),
        end = (j['end_time'] as String).substring(0, 5),
        graceMinutes = j['grace_minutes'] as int,
        branchId = j['branch_id'] as String?,
        breakAllowance = j['break_allowance_minutes'] as int? ?? 0,
        employeeCount = j['employee_count'] as int? ?? 0;

  final String id;
  final String name;
  final String start;
  final String end;
  final int graceMinutes;
  final String? branchId;
  final int breakAllowance;
  final int employeeCount;
}

class AttendanceRecord {
  AttendanceRecord.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        employeeCode = j['employee_code'] as String,
        employeeName = j['employee_name'] as String,
        workDate = DateTime.parse(j['work_date'] as String),
        checkIn = j['check_in_local'] as String?,
        checkOut = j['check_out_local'] as String?,
        checkInSource = j['check_in_source'] as String?,
        status = j['status'] as String,
        lateMinutes = j['late_minutes'] as int,
        earlyExitMinutes = j['early_exit_minutes'] as int,
        presentMinutes = j['present_minutes'] as int,
        breakMinutes = j['break_minutes'] as int,
        corrected = j['corrected'] as bool,
        correctionReason = j['correction_reason'] as String?;

  final String id;
  final String employeeCode;
  final String employeeName;
  final DateTime workDate;
  final String? checkIn;
  final String? checkOut;
  final String? checkInSource;
  final String status;
  final int lateMinutes;
  final int earlyExitMinutes;
  final int presentMinutes;
  final int breakMinutes;
  final bool corrected;
  final String? correctionReason;
}

class TodayInfo {
  TodayInfo.fromJson(Map<String, dynamic> j)
      : dayType = j['day_type'] as String,
        note = j['note'] as String?,
        timezone = j['timezone'] as String,
        shift = j['shift'] == null ? null : ShiftInfo.fromJson(j['shift'] as Map<String, dynamic>),
        record = j['record'] == null ? null : AttendanceRecord.fromJson(j['record'] as Map<String, dynamic>),
        canCheckIn = j['can_check_in'] as bool,
        canCheckOut = j['can_check_out'] as bool,
        networkRule = j['network_rule'] as bool? ?? false,
        onOfficeNetwork = j['on_office_network'] as bool?,
        faceMode = j['face_mode'] as String? ?? 'button',
        faceEnrolled = j['face_enrolled'] as bool? ?? false;

  final String dayType; // working | holiday | off | leave
  final String? note;
  final String timezone;
  final ShiftInfo? shift;
  final AttendanceRecord? record;
  final bool canCheckIn;
  final bool canCheckOut;
  final bool networkRule;
  final bool? onOfficeNetwork;
  final String faceMode; // button | face_or_button | face
  final bool faceEnrolled;
}

class DailyRow {
  DailyRow.fromJson(Map<String, dynamic> j)
      : employeeId = j['employee_id'] as String,
        code = j['employee_code'] as String,
        name = j['employee_name'] as String,
        branchName = j['branch_name'] as String,
        status = j['status'] as String,
        checkIn = j['check_in_local'] as String?,
        checkOut = j['check_out_local'] as String?,
        lateMinutes = j['late_minutes'] as int,
        breakMinutes = j['break_minutes'] as int? ?? 0;

  final String employeeId;
  final String code;
  final String name;
  final String branchName;
  final String status;
  final String? checkIn;
  final String? checkOut;
  final int lateMinutes;
  final int breakMinutes;
}

class DailySummary {
  DailySummary.fromJson(Map<String, dynamic> j)
      : totals = (j['totals'] as Map).map((k, v) => MapEntry(k as String, v as int)),
        rows = (j['rows'] as List).map((e) => DailyRow.fromJson(e as Map<String, dynamic>)).toList();

  final Map<String, int> totals;
  final List<DailyRow> rows;
}

class CalendarDay {
  CalendarDay.fromJson(Map<String, dynamic> j)
      : date = DateTime.parse(j['date'] as String),
        status = j['status'] as String,
        checkIn = j['check_in_local'] as String?,
        checkOut = j['check_out_local'] as String?,
        lateMinutes = j['late_minutes'] as int,
        note = j['note'] as String?;

  final DateTime date;
  final String status;
  final String? checkIn;
  final String? checkOut;
  final int lateMinutes;
  final String? note;
}

class CalendarMonth {
  CalendarMonth.fromJson(Map<String, dynamic> j)
      : days = (j['days'] as List).map((e) => CalendarDay.fromJson(e as Map<String, dynamic>)).toList(),
        totals = (j['totals'] as Map).map((k, v) => MapEntry(k as String, v as int));

  final List<CalendarDay> days;
  final Map<String, int> totals;
}

class AttendanceApi {
  AttendanceApi(this._api);

  final ApiClient _api;

  Future<TodayInfo> today() async => TodayInfo.fromJson(await _api.get('/attendance/today') as Map<String, dynamic>);

  Future<void> checkIn({String? faceToken}) => _api.post('/attendance/check-in', data: {'presence_confirmed': faceToken != null, 'face_token': faceToken});

  Future<void> checkOut({String? faceToken}) => _api.post('/attendance/check-out', data: {'face_token': faceToken});

  Future<CalendarMonth> calendar(String month, {String? employeeId}) async =>
      CalendarMonth.fromJson(await _api.get('/attendance/calendar', query: {'month': month, 'employee_id': employeeId}) as Map<String, dynamic>);

  Future<DailySummary> daily(DateTime date, {String? branchId}) async =>
      DailySummary.fromJson(await _api.get('/attendance/daily', query: {'date': isoDate(date), 'branch_id': branchId}) as Map<String, dynamic>);

  Future<PageResult<AttendanceRecord>> records({required DateTime from, required DateTime to, String? status, String? branchId, int page = 1}) async {
    final d = await _api.get('/attendance', query: {
      'from': isoDate(from),
      'to': isoDate(to),
      'status': status,
      'branch_id': branchId,
      'page': page,
      'page_size': 25,
    }) as Map<String, dynamic>;
    return PageResult(
      items: (d['items'] as List).map((e) => AttendanceRecord.fromJson(e as Map<String, dynamic>)).toList(),
      total: d['total'] as int,
      page: d['page'] as int,
      pageSize: d['page_size'] as int,
    );
  }

  /// Times are local (Pakistan) time without a zone, as the server expects.
  Future<void> correct(String id, {required String reason, String? checkIn, String? checkOut, bool clearCheckOut = false}) =>
      _api.patch('/attendance/$id', data: {
        'reason': reason,
        'check_in_at': ?checkIn,
        if (checkOut != null || clearCheckOut) 'check_out_at': checkOut,
      });

  /// A manager checks someone in or out right now (Team table).
  Future<void> mark(String employeeId, String action) => _api.post('/attendance/mark', data: {'employee_id': employeeId, 'action': action});

  Future<List<ShiftInfo>> shifts({String? branchId}) async =>
      ((await _api.get('/shifts', query: {'branch_id': branchId})) as List).map((e) => ShiftInfo.fromJson(e as Map<String, dynamic>)).toList();
}

final attendanceApiProvider = Provider<AttendanceApi>((ref) => AttendanceApi(ref.watch(apiClientProvider)));
