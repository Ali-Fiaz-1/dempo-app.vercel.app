import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/providers.dart';
import '../../core/theme.dart';
import '../attendance/attendance_api.dart' show isoDate;

double _d(Object? v) => (v as num).toDouble();
double? _dn(Object? v) => v == null ? null : (v as num).toDouble();

/// Score bands (SCOR-07).
const bandLabels = {
  'excellent': 'Excellent',
  'good': 'Good',
  'needs_improvement': 'Needs improvement',
  'low': 'Low',
};

Color bandColor(String band) => switch (band) {
      'excellent' => AppColors.accent,
      'good' => AppColors.primary,
      'needs_improvement' => AppColors.warning,
      _ => AppColors.danger,
    };

String scoreText(double? v) => v == null ? '—' : v.toStringAsFixed(1);

/// One part of the score (SCOR-04): value, weight and the points it adds.
class ScoreComponent {
  ScoreComponent.fromJson(Map<String, dynamic> j)
      : key = j['key'] as String,
        label = j['label'] as String,
        value = _dn(j['value']),
        weight = j['weight'] as int,
        included = j['included'] as bool,
        points = _d(j['points']);

  final String key;
  final String label;
  final double? value;
  final int weight;
  final bool included;
  final double points;
}

class DailyScore {
  DailyScore.fromJson(Map<String, dynamic> j)
      : employeeId = j['employee_id'] as String,
        employeeName = j['employee_name'] as String,
        employeeCode = j['employee_code'] as String,
        branchName = j['branch_name'] as String,
        workDate = DateTime.parse(j['work_date'] as String),
        score = _d(j['score']),
        band = j['band'] as String,
        components = (j['components'] as List).map((e) => ScoreComponent.fromJson(e as Map<String, dynamic>)).toList(),
        reasons = (j['reasons'] as List).cast<String>(),
        facts = (j['facts'] as Map).cast<String, dynamic>(),
        cameraCoverage = _d(j['camera_coverage']),
        isFinal = j['is_final'] as bool;

  final String employeeId;
  final String employeeName;
  final String employeeCode;
  final String branchName;
  final DateTime workDate;
  final double score;
  final String band;
  final List<ScoreComponent> components;
  final List<String> reasons;
  final Map<String, dynamic> facts;
  final double cameraCoverage;
  final bool isFinal;
}

class RankRow {
  RankRow.fromJson(Map<String, dynamic> j)
      : rank = j['rank'] as int,
        employeeId = j['employee_id'] as String,
        employeeName = j['employee_name'] as String,
        employeeCode = j['employee_code'] as String,
        branchName = j['branch_name'] as String,
        photoUrl = j['photo_url'] as String?,
        average = _d(j['average']),
        band = j['band'] as String,
        days = j['days'] as int;

  final int rank;
  final String employeeId;
  final String employeeName;
  final String employeeCode;
  final String branchName;
  final String? photoUrl;
  final double average;
  final String band;
  final int days;
}

class BranchScore {
  BranchScore.fromJson(Map<String, dynamic> j)
      : branchName = j['branch_name'] as String,
        average = _dn(j['average']),
        employees = j['employees'] as int;

  final String branchName;
  final double? average;
  final int employees;
}

class Rankings {
  Rankings.fromJson(Map<String, dynamic> j)
      : period = j['period'] as String,
        start = DateTime.parse(j['start'] as String),
        end = DateTime.parse(j['end'] as String),
        companyAverage = _dn(j['company_average']),
        topPerformer = j['top_performer'] == null ? null : RankRow.fromJson(j['top_performer'] as Map<String, dynamic>),
        top = _rows(j['top']),
        bottom = _rows(j['bottom']),
        lowPerformers = _rows(j['low_performers']),
        bands = (j['bands'] as Map).cast<String, int>(),
        branches = (j['branches'] as List).map((e) => BranchScore.fromJson(e as Map<String, dynamic>)).toList(),
        lowPerformerBelow = _d(j['low_performer_below']);

  static List<RankRow> _rows(Object? v) => (v as List).map((e) => RankRow.fromJson(e as Map<String, dynamic>)).toList();

  final String period;
  final DateTime start;
  final DateTime end;
  final double? companyAverage;
  final RankRow? topPerformer;
  final List<RankRow> top;
  final List<RankRow> bottom;
  final List<RankRow> lowPerformers;
  final Map<String, int> bands;
  final List<BranchScore> branches;
  final double lowPerformerBelow;
}

class GoalRow {
  GoalRow.fromJson(Map<String, dynamic> j)
      : employeeId = j['employee_id'] as String,
        employeeName = j['employee_name'] as String,
        branchName = j['branch_name'] as String,
        goal = _d(j['goal']),
        average = _dn(j['average']),
        daysScored = j['days_scored'] as int,
        daysAtGoal = j['days_at_goal'] as int,
        progress = _d(j['progress']),
        onTrack = j['on_track'] as bool;

  final String employeeId;
  final String employeeName;
  final String branchName;
  final double goal;
  final double? average;
  final int daysScored;
  final int daysAtGoal;
  final double progress;
  final bool onTrack;
}

class ScoreRule {
  ScoreRule.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String?,
        effectiveFrom = DateTime.parse(j['effective_from'] as String),
        weights = {
          'attendance': j['weight_attendance'] as int,
          'active': j['weight_active'] as int,
          'posture': j['weight_posture'] as int,
          'tasks': j['weight_tasks'] as int,
        },
        excellent = _d(j['band_excellent']),
        good = _d(j['band_good']),
        needsImprovement = _d(j['band_needs_improvement']),
        lowPerformerBelow = _d(j['low_performer_below']),
        goal = _d(j['goal_score']);

  final String? id;
  final DateTime effectiveFrom;
  final Map<String, int> weights;
  final double excellent;
  final double good;
  final double needsImprovement;
  final double lowPerformerBelow;
  final double goal;
}

class ScoresApi {
  ScoresApi(this._api);

  final ApiClient _api;

  static List<DailyScore> _scores(Object? v) => (v as List).map((e) => DailyScore.fromJson(e as Map<String, dynamic>)).toList();

  Future<List<DailyScore>> day(DateTime date) async => _scores(await _api.get('/scores', query: {'date': isoDate(date)}));

  Future<List<DailyScore>> mine({DateTime? start, DateTime? end}) async => _scores(await _api.get('/scores/me', query: {
        if (start != null) 'start': isoDate(start),
        if (end != null) 'end': isoDate(end),
      }));

  Future<List<DailyScore>> employee(String id) async => _scores(await _api.get('/scores/employee/$id'));

  Future<Rankings> rankings(String period, DateTime date) async =>
      Rankings.fromJson(await _api.get('/scores/rankings', query: {'period': period, 'date': isoDate(date)}) as Map<String, dynamic>);

  Future<List<GoalRow>> goals(DateTime month) async {
    final data = await _api.get('/scores/goals', query: {'month': '${month.year}-${month.month.toString().padLeft(2, '0')}'}) as Map;
    return (data['rows'] as List).map((e) => GoalRow.fromJson(e as Map<String, dynamic>)).toList();
  }

  Future<GoalRow> myGoal() async => GoalRow.fromJson(await _api.get('/scores/me/goal') as Map<String, dynamic>);

  Future<List<ScoreRule>> rules() async =>
      (await _api.get('/score-rules') as List).map((e) => ScoreRule.fromJson(e as Map<String, dynamic>)).toList();

  Future<void> saveRule(Map<String, dynamic> body) => _api.post('/score-rules', data: body);

  Future<void> deleteRule(String id) => _api.delete('/score-rules/$id');

  Future<int> recalculate(DateTime start, DateTime end) async {
    final data = await _api.post('/scores/recalculate', data: {'start': isoDate(start), 'end': isoDate(end)}) as Map;
    return data['scores'] as int;
  }
}

final scoresApiProvider = Provider<ScoresApi>((ref) => ScoresApi(ref.watch(apiClientProvider)));
