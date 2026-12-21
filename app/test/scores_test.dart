import 'package:dempo_app/core/theme.dart';
import 'package:dempo_app/features/scores/scores_api.dart';
import 'package:dempo_app/features/scores/scores_widgets.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:material_ui/material_ui.dart';

DailyScore _score({bool camera = true}) => DailyScore.fromJson({
      'employee_id': 'e1', 'employee_name': 'Hira Javed', 'employee_code': 'EMP005', 'branch_id': 'b1', 'branch_name': 'Lahore',
      'work_date': '2026-12-07', 'score': camera ? 80.2 : 94.4, 'band': camera ? 'good' : 'excellent',
      'components': [
        {'key': 'attendance', 'label': 'Attendance', 'value': camera ? 95.9 : 94.4, 'weight': 25, 'included': true, 'points': camera ? 24.0 : 94.4},
        {'key': 'active', 'label': 'Active time', 'value': camera ? 87.3 : null, 'weight': 35, 'included': camera, 'points': camera ? 30.6 : 0},
        {'key': 'posture', 'label': 'Posture', 'value': camera ? 88.0 : null, 'weight': 15, 'included': camera, 'points': camera ? 13.2 : 0},
        {'key': 'tasks', 'label': 'Tasks', 'value': camera ? 50.0 : null, 'weight': 25, 'included': camera, 'points': camera ? 12.4 : 0},
      ],
      'reasons': camera ? ['late 22 min', 'idle 48 min', 'bad posture 41 min'] : ['no camera data: Active time and Posture left out'],
      'facts': <String, dynamic>{}, 'camera_coverage': camera ? 83.0 : 0, 'is_final': true, 'computed_at': '2026-12-08T05:00:00',
    });

Future<void> _show(WidgetTester tester, DailyScore score) async {
  await tester.binding.setSurfaceSize(const Size(900, 1000));
  await tester.pumpWidget(MaterialApp(theme: buildDarkTheme(), home: Scaffold(body: SingleChildScrollView(child: ScoreBreakdown(score: score)))));
}

void main() {
  setUpAll(() async {
    GoogleFonts.config.allowRuntimeFetching = false;
    // Load the bundled font now, so it cannot finish loading in the middle of a test.
    for (final w in [FontWeight.w400, FontWeight.w500, FontWeight.w600, FontWeight.w700, FontWeight.w800]) {
      GoogleFonts.plusJakartaSans(fontWeight: w);
    }
    await GoogleFonts.pendingFonts();
  });

  test('the points add up to the score', () {
    final s = _score();
    expect(s.components.fold<double>(0, (a, c) => a + c.points), closeTo(s.score, 0.05));
  });

  testWidgets('the breakdown shows each part, its weight and points, and the reasons', (tester) async {
    await _show(tester, _score());
    expect(find.text('80.2'), findsWidgets);
    expect(find.text('Good'), findsOneWidget);
    expect(find.text('95.9'), findsOneWidget);
    expect(find.text('35%'), findsOneWidget);
    expect(find.text('30.6'), findsOneWidget);
    expect(find.text('late 22 min'), findsOneWidget);
    expect(find.text('bad posture 41 min'), findsOneWidget);
    expect(find.text('Camera coverage 83%'), findsOneWidget);
  });

  testWidgets('without camera data the camera parts are left out and say so', (tester) async {
    await _show(tester, _score(camera: false));
    expect(find.text('Left out'), findsNWidgets(3));
    expect(find.textContaining('share its points'), findsOneWidget);
    expect(find.text('Excellent'), findsOneWidget);
  });
}
