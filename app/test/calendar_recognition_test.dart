import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'package:dempo_app/core/theme.dart';
import 'package:dempo_app/features/calendar/calendar_screen.dart';
import 'package:dempo_app/features/recognition/recognition_api.dart';
import 'package:dempo_app/features/recognition/recognition_screen.dart';

void main() {
  testWidgets('the calendar lists the events of the chosen day', (tester) async {
    tester.view.physicalSize = const Size(900, 1600);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(ProviderScope(
      overrides: [
        calendarProvider('2026-12').overrideWith((ref) async => [
              CalendarEvent.fromJson({'day': '2026-12-14', 'kind': 'meeting', 'title': 'Weekly plan', 'detail': '11:00 AM', 'link': '/meetings'}),
              CalendarEvent.fromJson({'day': '2026-12-25', 'kind': 'holiday', 'title': 'Quaid Day', 'detail': null, 'link': null}),
            ]),
      ],
      child: MaterialApp(theme: buildDarkTheme(), home: Scaffold(body: CalendarScreen(today: DateTime(2026, 12, 14)))),
    ));
    await tester.pumpAndSettle();
    expect(find.text('December 2026'), findsOneWidget);
    expect(find.text('Weekly plan'), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('day-25')));
    await tester.pumpAndSettle();
    expect(find.text('Quaid Day'), findsOneWidget);
    expect(find.text('Weekly plan'), findsNothing);
  });

  testWidgets('a recognition says who was praised, for what and by whom', (tester) async {
    final item = Recognition.fromJson({
      'id': '1', 'badge': 'helpful', 'badge_name': 'Helpful', 'message': 'Helped a new colleague', 'employee_name': 'Sara Khan',
      'from_name': 'Ali Raza', 'mine': false, 'can_delete': false, 'created_at': '2026-12-20T10:00:00Z',
    });
    await tester.pumpWidget(MaterialApp(theme: buildDarkTheme(), home: Scaffold(body: RecognitionTile(item: item))));
    expect(find.text('Sara Khan · Helpful'), findsOneWidget);
    expect(find.text('Helped a new colleague'), findsOneWidget);
    expect(find.textContaining('From Ali Raza'), findsOneWidget);
  });
}
