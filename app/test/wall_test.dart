import 'package:dempo_app/core/models.dart';
import 'package:dempo_app/core/theme.dart';
import 'package:dempo_app/features/alerts/alerts_api.dart';
import 'package:dempo_app/features/auth/auth_controller.dart';
import 'package:dempo_app/features/scores/scores_api.dart';
import 'package:dempo_app/features/wall/wall_screen.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:material_ui/material_ui.dart';

Map<String, dynamic> _row(int rank, String name, double avg) => {
      'rank': rank, 'employee_id': 'e$rank', 'employee_name': name, 'employee_code': 'EMP00$rank', 'branch_name': 'Lahore',
      'photo_url': null, 'average': avg, 'band': 'excellent', 'days': 1,
    };

void main() {
  setUpAll(() async {
    GoogleFonts.config.allowRuntimeFetching = false;
    // Load the bundled font now, so it cannot finish loading in the middle of a test.
    for (final w in [FontWeight.w400, FontWeight.w500, FontWeight.w600, FontWeight.w700, FontWeight.w800]) {
      GoogleFonts.plusJakartaSans(fontWeight: w);
    }
    await GoogleFonts.pendingFonts();
  });

  testWidgets('the wall shows the counts, the top performers and the average', (tester) async {
    final rankings = Rankings.fromJson({
      'period': 'day', 'start': '2026-12-17', 'end': '2026-12-17', 'company_average': 78.4, 'top_performer': _row(1, 'Hira Javed', 93.5),
      'top': [_row(1, 'Hira Javed', 93.5), _row(2, 'Usman Tariq', 90.0)], 'bottom': <dynamic>[], 'low_performers': <dynamic>[],
      'bands': {'excellent': 2, 'good': 0, 'needs_improvement': 0, 'low': 0}, 'branches': <dynamic>[], 'low_performer_below': 70.0,
    });
    final data = WallData(
      totals: {'working': 12, 'idle': 3, 'inactive': 1, 'absent': 4, 'on_leave': 2},
      rankings: rankings,
      alerts: AlertSummary.fromJson({'open': 2, 'critical_open': 1, 'by_kind': {'inactivity': 1}}),
      at: DateTime(2026, 12, 17, 10),
    );
    final me = Me(id: 'u', email: 'a@b.c', fullName: 'Ali', role: RoleInfo(key: 'admin', name: 'Admin', scope: 'all', permissions: {'monitoring.view'}));
    await tester.binding.setSurfaceSize(const Size(1600, 900));
    await tester.pumpWidget(ProviderScope(
      overrides: [wallDataProvider.overrideWith((ref) async => data), currentUserProvider.overrideWithValue(me)],
      child: MaterialApp(theme: buildDarkTheme(), home: const WallScreen()),
    ));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 600));
    expect(find.text('12'), findsOneWidget);
    expect(find.text('Working'), findsOneWidget);
    expect(find.text('78.4'), findsOneWidget);
    expect(find.text('Top performers today'), findsOneWidget);
    expect(find.text('Hira Javed'), findsOneWidget);
    await tester.pump(const Duration(seconds: 16)); // the list rotates to the open alerts
    await tester.pump(const Duration(milliseconds: 600));
    expect(find.text('Open alerts'), findsOneWidget);
    expect(find.text('2 open · 1 critical'), findsOneWidget);
    await tester.pumpWidget(const SizedBox());
  });
}
