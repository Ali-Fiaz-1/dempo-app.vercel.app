import 'package:dempo_app/core/models.dart';
import 'package:dempo_app/core/theme.dart';
import 'package:dempo_app/features/notifications/notifications_api.dart';
import 'package:dempo_app/features/shell/command_palette.dart';
import 'package:dempo_app/features/shell/navigation.dart';
import 'package:dempo_app/shared/widgets.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:material_ui/material_ui.dart';

Me _me(String role, List<String> permissions, {String scope = 'branch'}) => Me.fromJson({
      'id': '1',
      'email': 'user@dempo.test',
      'full_name': 'Test User',
      'role': {'key': role, 'name': role, 'scope': scope, 'permissions': permissions},
      'branch': {'id': 'b1', 'name': 'Lahore Head Office', 'city': 'Lahore'},
    });

void main() {
  setUpAll(() async {
    GoogleFonts.config.allowRuntimeFetching = false;
    // Load the bundled font now, so it cannot finish loading in the middle of a test.
    for (final w in [FontWeight.w400, FontWeight.w500, FontWeight.w600, FontWeight.w700, FontWeight.w800]) {
      GoogleFonts.plusJakartaSans(fontWeight: w);
    }
    await GoogleFonts.pendingFonts();
  });

  group('theme', () {
    test('light and dark themes carry their own palette', () {
      expect(buildDarkTheme().extension<AppPalette>(), AppPalette.dark);
      expect(buildLightTheme().extension<AppPalette>(), AppPalette.light);
      expect(buildLightTheme().brightness, Brightness.light);
      expect(AppPalette.light.textPrimary, isNot(AppPalette.dark.textPrimary));
    });

    test('palette blends smoothly between themes', () {
      final mid = AppPalette.dark.lerp(AppPalette.light, 0.5);
      expect(mid.background, Color.lerp(AppPalette.dark.background, AppPalette.light.background, 0.5));
    });
  });

  group('navigation', () {
    test('employee sees only their own pages', () {
      final me = _me('employee', ['attendance.self', 'tasks.self', 'announcements.view', 'scores.self'], scope: 'self');
      final paths = sectionsFor(me).expand((s) => s.items).map((i) => i.path).toList();
      expect(paths, containsAll(['/dashboard', '/attendance', '/leave', '/tasks', '/announcements', '/scores']));
      expect(paths, isNot(contains('/employees')));
      expect(paths, isNot(contains('/settings')));
      expect(paths, isNot(contains('/audit')));
    });

    test('sections with no visible page are hidden', () {
      final me = _me('employee', ['attendance.self'], scope: 'self');
      final titles = sectionsFor(me).map((s) => s.title).toList();
      expect(titles, ['Overview', 'Time', 'Work']); // Work holds Wallet, Team chat and Games for everyone
    });

    test('the current page is found for nested paths', () {
      expect(navItemFor('/employees')!.label, 'Employees');
      expect(navItemFor('/tasks/123')!.label, 'Tasks');
      expect(navItemFor('/nowhere'), isNull);
    });

    test('pages that are not built yet name their roadmap part', () {
      for (final item in allNavItems.where((i) => !i.ready)) {
        expect(item.comingIn, matches(RegExp(r'^Part \d\.\d$')), reason: item.label);
        expect(item.description, isNotNull, reason: item.label);
      }
      expect(navItemFor('/dashboard')!.ready, isTrue);
    });
  });

  group('command palette', () {
    final admin = _me('super_admin', ['employees.view', 'branches.view', 'settings.manage', 'audit.view'], scope: 'all');

    test('empty search lists pages then actions', () {
      final results = paletteCommands(admin, '', showing: Brightness.dark);
      expect(results.first.group, 'Pages');
      expect(results.last.group, 'Actions');
      expect(results.map((r) => r.label), contains('Switch to light theme'));
    });

    test('search matches labels and keywords', () {
      expect(paletteCommands(admin, 'staff', showing: Brightness.dark).map((r) => r.label), ['Employees']);
      expect(paletteCommands(admin, 'theme', showing: Brightness.light).map((r) => r.label), ['Switch to dark theme']);
    });

    test('pages the user cannot open never show', () {
      final employee = _me('employee', ['attendance.self'], scope: 'self');
      final labels = paletteCommands(employee, '', showing: Brightness.dark).map((r) => r.label);
      expect(labels, isNot(contains('Employees')));
      expect(labels, isNot(contains('Settings')));
    });
  });

  test('time ago reads naturally', () {
    final now = DateTime(2026, 12, 15, 12);
    expect(timeAgo(now.subtract(const Duration(seconds: 20)), now: now), 'Just now');
    expect(timeAgo(now.subtract(const Duration(minutes: 5)), now: now), '5 min ago');
    expect(timeAgo(now.subtract(const Duration(hours: 3)), now: now), '3 h ago');
    expect(timeAgo(now.subtract(const Duration(days: 1)), now: now), 'Yesterday');
    expect(timeAgo(DateTime(2026, 12, 1), now: now), '1 Dec');
  });

  testWidgets('toasts show, stack up to three, and leave by themselves', (tester) async {
    AppToast.reset();
    await tester.pumpWidget(MaterialApp(
      theme: buildDarkTheme(),
      home: Builder(
        builder: (context) => Scaffold(
          body: TextButton(
            onPressed: () {
              for (var i = 1; i <= 4; i++) {
                AppToast.show(context, 'Saved $i', kind: ToastKind.success);
              }
            },
            child: const Text('go'),
          ),
        ),
      ),
    ));
    await tester.tap(find.text('go'));
    await tester.pump(const Duration(milliseconds: 300));
    expect(AppToast.visibleMessages, ['Saved 2', 'Saved 3', 'Saved 4']);
    expect(find.text('Saved 4'), findsOneWidget);
    await tester.pump(const Duration(seconds: 4));
    expect(AppToast.visibleMessages, isEmpty);
  });

  testWidgets('empty state shows title, help and action in both themes', (tester) async {
    for (final theme in [buildDarkTheme(), buildLightTheme()]) {
      await tester.pumpWidget(MaterialApp(
        theme: theme,
        home: Scaffold(
          body: EmptyState(
            title: 'No tasks yet',
            message: 'Create the first task for your team.',
            action: FilledButton(onPressed: () {}, child: const Text('New task')),
          ),
        ),
      ));
      expect(find.text('No tasks yet'), findsOneWidget);
      expect(find.text('New task'), findsOneWidget);
    }
  });

  testWidgets('skeleton list animates without errors', (tester) async {
    await tester.pumpWidget(MaterialApp(theme: buildLightTheme(), home: const Scaffold(body: SkeletonList(rows: 3))));
    await tester.pump(const Duration(milliseconds: 700));
    expect(find.byType(SkeletonBox), findsWidgets);
    expect(tester.takeException(), isNull);
  });
}
