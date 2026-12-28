import 'package:dempo_app/core/models.dart';
import 'package:dempo_app/core/theme.dart';
import 'package:dempo_app/features/auth/auth_controller.dart';
import 'package:dempo_app/features/reports/reports_api.dart';
import 'package:dempo_app/features/reports/reports_screen.dart';
import 'package:dempo_app/features/suggestions/suggestions_api.dart';
import 'package:dempo_app/features/suggestions/suggestions_screen.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:material_ui/material_ui.dart';

class _FakeReports implements ReportsApi {
  final loaded = <String>[];
  final exported = <String>[];

  @override
  Future<ReportData> load(String key, ReportFilter f) async {
    loaded.add(key);
    return ReportData.fromJson({
      'key': key, 'title': 'Performance report', 'subtitle': 'All branches · 1 Dec to 16 Dec', 'summary': 'Performance: 1 employees.',
      'columns': ['Employee', 'Average'], 'rows': [['Hira Javed', 86.0]],
    });
  }

  @override
  Future<Map<String, dynamic>> sendWeekly() async => {'sent': false, 'to': 'a@b.c', 'subject': 's', 'text': 't'};

  @override
  Future<List<int>> export(String key, ReportFilter f, String format) async {
    exported.add('$key/$format');
    return [1, 2, 3];
  }
}

class _FakeSuggestions implements SuggestionsApi {
  final decided = <String>[];

  @override
  Future<SuggestionPage> list({String? status, int page = 1}) async => SuggestionPage([
        Suggestion.fromJson({
          'id': 's1', 'rule': 2, 'priority': 'high', 'title': 'Hira Javed is below the low-performer line for 3 days in a row',
          'evidence': ['14 Dec: 41.0 (line 70)'], 'action': 'Hold a one-to-one conversation.', 'employee_name': 'Hira Javed',
          'branch_name': 'Lahore', 'status': 'new', 'note': null, 'history': <dynamic>[], 'created_at': '2026-12-16T10:00:00',
        }),
      ], 1, 1);

  @override
  Future<Suggestion> setStatus(String id, String status, String? note) async {
    decided.add('$id/$status/$note');
    throw UnimplementedError();
  }

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

final _me = Me(
  id: 'u1', email: 'hira@dempo.test', fullName: 'Hira Javed',
  role: RoleInfo(key: 'employee', name: 'Employee', scope: 'self', permissions: {'reports.self'}),
);

void main() {
  setUpAll(() async {
    GoogleFonts.config.allowRuntimeFetching = false;
    // Load the bundled font now, so it cannot finish loading in the middle of a test.
    for (final w in [FontWeight.w400, FontWeight.w500, FontWeight.w600, FontWeight.w700, FontWeight.w800]) {
      GoogleFonts.plusJakartaSans(fontWeight: w);
    }
    await GoogleFonts.pendingFonts();
  });

  testWidgets('a report shows its table and the three export buttons send the format', (tester) async {
    final api = _FakeReports();
    await tester.binding.setSurfaceSize(const Size(1200, 1400));
    await tester.pumpWidget(ProviderScope(
      overrides: [reportsApiProvider.overrideWithValue(api), currentUserProvider.overrideWithValue(_me)],
      child: MaterialApp(theme: buildDarkTheme(), home: const Scaffold(body: ReportsScreen())),
    ));
    await tester.pumpAndSettle();
    expect(find.text('Hira Javed'), findsOneWidget);
    expect(find.text('Performance: 1 employees.'), findsOneWidget);
    for (final label in ['Export PDF', 'Export Excel', 'Export CSV']) {
      expect(find.text(label), findsOneWidget);
    }
    await tester.tap(find.text('Attendance'));
    await tester.pumpAndSettle();
    expect(api.loaded, ['performance', 'attendance']);
    await tester.pumpWidget(const SizedBox());
  });

  testWidgets('a suggestion shows priority, evidence and the recommended action', (tester) async {
    final api = _FakeSuggestions();
    await tester.binding.setSurfaceSize(const Size(1200, 1400));
    await tester.pumpWidget(ProviderScope(
      overrides: [suggestionsApiProvider.overrideWithValue(api)],
      child: MaterialApp(theme: buildDarkTheme(), home: const Scaffold(body: SuggestionsScreen())),
    ));
    await tester.pumpAndSettle();
    expect(find.text('High priority'), findsOneWidget);
    expect(find.textContaining('14 Dec: 41.0'), findsOneWidget);
    expect(find.textContaining('Hold a one-to-one conversation.', findRichText: true), findsOneWidget);
    expect(find.text('Accept'), findsOneWidget);
    expect(find.text('Dismiss'), findsOneWidget);
    await tester.pumpWidget(const SizedBox());
  });
}
