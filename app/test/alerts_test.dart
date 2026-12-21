import 'package:dempo_app/features/alerts/alerts_api.dart';
import 'package:dempo_app/features/alerts/alerts_screen.dart';
import 'package:dempo_app/core/theme.dart';
import 'package:dempo_app/shared/toast.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:material_ui/material_ui.dart';

Map<String, dynamic> _alert(String id, String kind, String severity, {bool done = false}) => {
      'id': id, 'kind': kind, 'kind_label': alertKinds[kind], 'severity': severity, 'title': 'Hira Javed has been inactive',
      'body': 'No movement for 15 minutes at the seat.', 'employee_id': 'e1', 'employee_name': 'Hira Javed', 'branch_id': 'b1',
      'branch_name': 'Lahore', 'link': '/live', 'triggered_at': DateTime.now().toUtc().toIso8601String(),
      'acknowledged_at': done ? DateTime.now().toUtc().toIso8601String() : null,
      'acknowledged_by_name': done ? 'Usman Tariq' : null, 'can_acknowledge': true,
    };

class _FakeApi implements AlertsApi {
  _FakeApi(this.items);

  final List<AppAlert> items;
  final acknowledged = <String>[];
  final queries = <String>[];

  @override
  Future<AlertPage> history({String? kind, String? severity, String? employeeId, bool? acknowledged, DateTimeRange? range, int page = 1}) async {
    queries.add('$kind/$severity/$acknowledged');
    return AlertPage(items, items.length);
  }

  @override
  Future<AlertSummary> summary() async => AlertSummary.fromJson({'open': 0, 'critical_open': 0, 'by_kind': <String, int>{}});

  @override
  Future<String?> pushKey() async => null;

  @override
  Future<void> pushSubscribe(Map<String, dynamic> subscription) async {}

  @override
  Future<void> pushUnsubscribe(String endpoint) async {}

  @override
  Future<AppAlert> acknowledge(String id) async {
    acknowledged.add(id);
    return items.first;
  }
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

  testWidgets('history shows severity and who acknowledged, and Mark as seen sends the id', (tester) async {
    final api = _FakeApi([
      AppAlert.fromJson(_alert('a1', 'inactivity', 'critical')),
      AppAlert.fromJson(_alert('a2', 'bad_posture', 'medium', done: true)),
    ]);
    await tester.binding.setSurfaceSize(const Size(1200, 1400));
    await tester.pumpWidget(ProviderScope(
      overrides: [alertsApiProvider.overrideWithValue(api)],
      child: MaterialApp(theme: buildDarkTheme(), home: const Scaffold(body: AlertsScreen())),
    ));
    await tester.pumpAndSettle();
    expect(find.text('Critical'), findsOneWidget);
    expect(find.text('Medium'), findsOneWidget);
    expect(find.textContaining('Usman Tariq'), findsOneWidget);
    expect(find.text('Mark as seen'), findsOneWidget);
    await tester.tap(find.text('Mark as seen'));
    await tester.pumpAndSettle();
    expect(AppToast.visibleMessages, isEmpty);
    expect(api.acknowledged, ['a1']);
    expect(api.queries.length, 2); // loaded again after the acknowledgement
    await tester.pumpWidget(const SizedBox());
    await tester.pump(const Duration(seconds: 2));
  });

  testWidgets('an empty history says so', (tester) async {
    await tester.binding.setSurfaceSize(const Size(1200, 1400));
    await tester.pumpWidget(ProviderScope(
      overrides: [alertsApiProvider.overrideWithValue(_FakeApi([]))],
      child: MaterialApp(theme: buildDarkTheme(), home: const Scaffold(body: AlertsScreen())),
    ));
    await tester.pumpAndSettle();
    expect(find.textContaining('No alerts match'), findsOneWidget);
  });
}
