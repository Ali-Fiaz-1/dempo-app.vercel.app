import 'package:dempo_app/core/theme.dart';
import 'package:dempo_app/features/settings/profiles_api.dart';
import 'package:dempo_app/features/settings/profiles_tab.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:material_ui/material_ui.dart';

final _options = ProfileOptions.fromJson({
  'positions': ['Flutter Developer', 'Support Agent'],
  'departments': [
    {'id': 'd1', 'name': 'Engineering', 'branch_name': 'Lahore'},
    {'id': 'd2', 'name': 'Customer Support', 'branch_name': 'Lahore'},
  ],
});

ThresholdProfile _desk() => ThresholdProfile.fromJson({
      'id': 'p1', 'name': 'Desk', 'description': null, 'is_default': true, 'max_neck_deg': 30, 'max_torso_lean_deg': 20,
      'max_shoulder_tilt_deg': 10, 'movement_limit': 0.03, 'idle_after_minutes': 3, 'inactive_after_minutes': 15,
      'positions': <String>[], 'department_ids': ['d1'], 'employee_count': 12,
    });

/// Opens the dialog and returns a function that gives what it popped.
Future<Map<String, dynamic>? Function()> _open(WidgetTester tester, {ThresholdProfile? profile, Map<String, String> taken = const {}}) async {
  Map<String, dynamic>? result;
  await tester.binding.setSurfaceSize(const Size(1200, 1400));
  await tester.pumpWidget(MaterialApp(
    theme: buildDarkTheme(),
    home: Builder(
      builder: (context) => Scaffold(
        body: TextButton(
          onPressed: () async => result = await showDialog<Map<String, dynamic>>(
            context: context,
            builder: (_) => ProfileDialog(profile: profile, options: _options, taken: taken),
          ),
          child: const Text('open'),
        ),
      ),
    ),
  ));
  await tester.tap(find.text('open'));
  await tester.pumpAndSettle();
  return () => result;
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

  testWidgets('a new profile starts from the Annex B values and sends what was chosen', (tester) async {
    final popped = await _open(tester);
    expect(find.text('30'), findsOneWidget);
    expect(find.text('0.03'), findsOneWidget);
    await tester.enterText(find.widgetWithText(TextFormField, 'Name'), 'Call centre night');
    await tester.enterText(find.widgetWithText(TextFormField, '30'), '35');
    await tester.tap(find.text('Customer Support · Lahore'));
    await tester.tap(find.text('Support Agent'));
    await tester.pump();
    await tester.tap(find.text('Save'));
    await tester.pumpAndSettle();
    final body = popped()!;
    expect(body['name'], 'Call centre night');
    expect(body['max_neck_deg'], 35);
    expect(body['movement_limit'], 0.03);
    expect(body['department_ids'], ['d2']);
    expect(body['positions'], ['Support Agent']);
  });

  testWidgets('limits out of range are refused', (tester) async {
    final popped = await _open(tester, profile: _desk());
    await tester.enterText(find.widgetWithText(TextFormField, '30'), '100');
    await tester.tap(find.text('Save'));
    await tester.pumpAndSettle();
    expect(find.text('5.0 to 80.0'), findsOneWidget);
    expect(popped(), isNull);
  });

  testWidgets('a position already in another profile cannot be picked', (tester) async {
    await _open(tester, profile: _desk(), taken: {'support agent': 'Call centre'});
    final chip = tester.widget<FilterChip>(find.widgetWithText(FilterChip, 'Support Agent'));
    expect(chip.onSelected, isNull);
    final engineering = tester.widget<FilterChip>(find.widgetWithText(FilterChip, 'Engineering · Lahore'));
    expect(engineering.selected, isTrue);
  });
}
