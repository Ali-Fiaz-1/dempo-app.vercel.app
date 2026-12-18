import 'package:dempo_app/core/models.dart';
import 'package:dempo_app/core/theme.dart';
import 'package:dempo_app/features/assistant/assistant_api.dart';
import 'package:dempo_app/features/assistant/assistant_panel.dart';
import 'package:dempo_app/features/auth/auth_controller.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:material_ui/material_ui.dart';

class _SignedIn extends AuthController {
  @override
  AuthState build() => Authenticated(Me.fromJson({
        'id': 'u1',
        'email': 'employee@dempo.test',
        'full_name': 'Hira Javed',
        'role': {'key': 'employee', 'name': 'Employee', 'scope': 'self', 'permissions': ['attendance.self']},
      }));
}

class _FakeApi implements AssistantApi {
  final asked = <String>[];
  Map<String, dynamic>? lastArgs;

  @override
  Future<AssistantReply> ask(String message, {required List<Map<String, String>> history, required String level, required List<String> routes, String? current}) async {
    asked.add(message);
    lastArgs = {'level': level, 'routes': routes, 'current': current, 'history': history};
    return AssistantReply.fromJson({
      'answer': 'Open the Leave page and press Request leave.',
      'mode': 'claude',
      'actions': [
        {'type': 'navigate', 'label': 'Open Leave', 'route': '/leave'},
        {'type': 'apply_leave', 'label': 'Apply leave', 'leave_type': 'sick', 'start_date': '2026-12-21', 'end_date': '2026-12-22', 'reason': 'Fever'},
      ],
      'suggestions': [],
    });
  }
}

void main() {
  setUpAll(() => GoogleFonts.config.allowRuntimeFetching = false);

  test('actions explain themselves in plain words', () {
    final leave = AssistantAction.fromJson({'type': 'apply_leave', 'label': 'x', 'leave_type': 'sick', 'start_date': '2026-12-21', 'end_date': '2026-12-22', 'reason': 'Fever'});
    expect(leave.summary, contains('sick leave request from 21/12/2026 to 22/12/2026'));
    expect(leave.summary, contains('Fever'));
    expect(AssistantAction.fromJson({'type': 'check_in', 'label': 'x'}).summary, contains('Check you in'));
  });

  testWidgets('ask a question, get an answer and confirm cards; nothing runs by itself', (tester) async {
    final api = _FakeApi();
    await tester.binding.setSurfaceSize(const Size(1200, 900));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    await tester.pumpWidget(ProviderScope(
      overrides: [authControllerProvider.overrideWith(_SignedIn.new), assistantApiProvider.overrideWithValue(api)],
      child: MaterialApp(theme: buildLightTheme(), home: const Scaffold(body: AssistantPanel(location: '/attendance'))),
    ));
    expect(find.textContaining('Hello Hira'), findsOneWidget);
    expect(find.text('Simple'), findsOneWidget);
    expect(find.text('Detailed'), findsOneWidget);

    await tester.enterText(find.byType(TextField), 'how do I request leave');
    await tester.tap(find.byTooltip('Send'));
    await tester.pumpAndSettle();

    expect(api.asked, ['how do I request leave']);
    expect(api.lastArgs!['current'], '/attendance');
    expect(api.lastArgs!['level'], 'simple');
    expect(find.text('Open the Leave page and press Request leave.', skipOffstage: false), findsOneWidget);
    expect(find.text('Apply leave'), findsOneWidget);
    expect(find.textContaining('Fever'), findsOneWidget);
    expect(find.text('Confirm'), findsOneWidget);
    expect(find.text('Open'), findsOneWidget);

    await tester.tap(find.text('Not now').last);
    await tester.pump();
    expect(find.text('Handled'), findsOneWidget);
  });
}
