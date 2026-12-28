import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/providers.dart';
import '../attendance/attendance_api.dart' show isoDate;

/// The reports of the hub (REPT-01 to REPT-05).
const reportKinds = {
  'performance': 'Performance',
  'employee': 'Employee',
  'attendance': 'Attendance',
  'tasks': 'Tasks',
  'posture': 'Posture',
  'posture_log': 'Posture log',
  'branches': 'Branches',
  'timesheet': 'Timesheet',
};

const reportBlurbs = {
  'performance': 'Scores per employee with the four parts, best and worst day and the 7-day trend.',
  'employee': 'One line per employee: attendance, lateness, average score and tasks.',
  'attendance': 'Every attendance record: check-in and check-out, lateness, breaks and source.',
  'tasks': 'Tasks due in the period, their status and whether they were on time.',
  'posture': 'Share of good and bad posture and working, idle and absent minutes.',
  'posture_log': 'The posture event log, newest first, for the people you can see.',
  'branches': 'Branch comparison: average score, top and lowest employee.',
  'timesheet': 'For payroll: days to work, days present, late and absent days, hours worked and overtime for each person.',
};

class ReportData {
  ReportData.fromJson(Map<String, dynamic> j)
      : key = j['key'] as String,
        title = j['title'] as String,
        subtitle = j['subtitle'] as String,
        summary = j['summary'] as String,
        columns = (j['columns'] as List).cast<String>(),
        rows = (j['rows'] as List).map((r) => (r as List).map((c) => c == null ? '' : '$c').toList()).toList();

  final String key;
  final String title;
  final String subtitle;
  final String summary;
  final List<String> columns;
  final List<List<String>> rows;
}

class ReportFilter {
  const ReportFilter({required this.range, this.branchId});

  final DateTimeRange range;
  final String? branchId;

  Map<String, dynamic> get query => {
        'start': isoDate(range.start),
        'end': isoDate(range.end),
        'branch_id': ?branchId,
      };
}

class ReportsApi {
  ReportsApi(this._api);

  final ApiClient _api;

  Future<ReportData> load(String key, ReportFilter f) async =>
      ReportData.fromJson(await _api.get('/reports/$key', query: f.query) as Map<String, dynamic>);

  /// E-mails me last week's summary and returns it: {sent, to, subject, text}.
  Future<Map<String, dynamic>> sendWeekly() async => await _api.post('/reports/weekly/send-me') as Map<String, dynamic>;

  Future<List<int>> export(String key, ReportFilter f, String format) {
    final q = {...f.query, 'format': format}.entries.map((e) => '${e.key}=${Uri.encodeQueryComponent('${e.value}')}').join('&');
    return _api.download('/reports/$key/export?$q');
  }
}

final reportsApiProvider = Provider<ReportsApi>((ref) => ReportsApi(ref.watch(apiClientProvider)));
