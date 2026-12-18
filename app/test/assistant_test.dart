import 'package:dempo_app/core/models.dart';
import 'package:dempo_app/core/theme.dart';
import 'package:dempo_app/features/assistant/assistant_api.dart';
import 'package:dempo_app/features/assistant/assistant_panel.dart';
import 'package:dempo_app/features/assistant/voice_logic.dart';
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
  voiceTests();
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

void voiceTests() {
  group('voice cut-in', () {
    test('its own voice coming back through the speakers is not an interruption', () {
      const spoken = 'Open Leave. Press Request leave, choose the type and the dates, then press Send request.';
      expect(isEcho('press request leave choose the type', spoken), isTrue);
      expect(isInterruption('press request leave choose the type', spoken), isFalse);
    });

    test('a different sentence stops it; a cough or one tiny word does not', () {
      const spoken = 'Open Leave. Press Request leave, choose the type and the dates, then press Send request.';
      expect(isInterruption('stop show me Karachi instead', spoken), isTrue);
      expect(isInterruption('stop', spoken), isTrue);
      expect(isInterruption('uh', spoken), isFalse);
      expect(isInterruption('', spoken), isFalse);
    });

    test('three voice styles differ in pitch', () {
      expect(voiceStyles.map((s) => s.label), ['Woman', 'Man', 'Girl']);
      expect(voiceStyles[1].pitch, lessThan(voiceStyles[0].pitch));
      expect(voiceStyles[2].pitch, greaterThan(voiceStyles[0].pitch));
    });
  });
}
