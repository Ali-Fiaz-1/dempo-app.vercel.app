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
  setUpAll(() async {
    GoogleFonts.config.allowRuntimeFetching = false;
    // Load the bundled font now, so it cannot finish loading in the middle of a test.
    for (final w in [FontWeight.w400, FontWeight.w500, FontWeight.w600, FontWeight.w700, FontWeight.w800]) {
      GoogleFonts.plusJakartaSans(fontWeight: w);
    }
    await GoogleFonts.pendingFonts();
  });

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
    expect(find.textContaining('Assalam-o-Alaikum Hira'), findsOneWidget);
    expect(find.text('Short'), findsOneWidget);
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
    expect(find.byIcon(Icons.arrow_forward_rounded), findsOneWidget); // the open-page button is a quick chip, not a confirm card

    await tester.tap(find.text('Not now').last);
    await tester.pump();
    expect(find.text('Handled'), findsOneWidget);
  });

  testWidgets('the chat stays when the assistant is closed and opened again (and so when the page changes)', (tester) async {
    final api = _FakeApi();
    await tester.binding.setSurfaceSize(const Size(1200, 900));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    final container = ProviderContainer(overrides: [authControllerProvider.overrideWith(_SignedIn.new), assistantApiProvider.overrideWithValue(api)]);
    addTearDown(container.dispose);
    container.read(assistantOpenProvider.notifier).toggle();
    var location = '/attendance';
    late StateSetter rebuild;
    await tester.pumpWidget(UncontrolledProviderScope(
      container: container,
      child: MaterialApp(
        theme: buildLightTheme(),
        home: Scaffold(
          body: StatefulBuilder(builder: (context, set) {
            rebuild = set;
            return AssistantDock(location: location);
          }),
        ),
      ),
    ));
    await tester.enterText(find.byType(TextField), 'how do I request leave');
    await tester.tap(find.byTooltip('Send'));
    await tester.pumpAndSettle();
    expect(find.text('Open the Leave page and press Request leave.'), findsOneWidget);

    rebuild(() => location = '/leave'); // the person moved to another page
    await tester.pumpAndSettle();
    expect(find.text('Open the Leave page and press Request leave.'), findsOneWidget);

    container.read(assistantOpenProvider.notifier).close();
    await tester.pumpAndSettle();
    expect(find.text('Open the Leave page and press Request leave.'), findsNothing); // hidden
    container.read(assistantOpenProvider.notifier).toggle();
    await tester.pumpAndSettle();
    expect(find.text('Open the Leave page and press Request leave.'), findsOneWidget); // and still there
    await tester.enterText(find.byType(TextField), 'next');
    await tester.tap(find.byTooltip('Send'));
    await tester.pumpAndSettle();
    expect(api.lastArgs!['current'], '/leave');
  });
}

void voiceTests() {
  group('voice cut-in', () {
    test('its own voice coming back through the speakers is not an interruption', () {
      const spoken = 'Open Leave. Press Request leave, choose the type and the dates, then press Send request.';
      expect(isEcho('press request leave choose the type', spoken), isTrue);
      expect(isInterruption('press request leave choose the type', spoken), isFalse);
    });

    test('only a stop word interrupts; its own misheard voice never does', () {
      const spoken = 'Sure, here is what I found. About Live board: shows every employee of your scope right now.';
      expect(isInterruption('So here\'s what I found', spoken), isFalse); // the loop from the screen recording
      expect(isEcho('So here\'s what I found', spoken), isTrue);
      expect(isInterruption('show me Karachi instead', spoken), isFalse);
      expect(isInterruption('stop', spoken), isTrue);
      expect(isInterruption('ruko ruko', spoken), isTrue);
      expect(isInterruption('', spoken), isFalse);
      expect(isInterruption('stop', 'Press Stop to end the timer.'), isFalse); // the answer itself says stop
    });

    test('one clear voice is chosen, natural ones first, at a normal pitch', () {
      expect(pickVoiceName(const ['Microsoft David - English (United States)', 'Microsoft Zira - English (United States)']), contains('Zira'));
      expect(pickVoiceName(const ['Microsoft David', 'Microsoft Aria Online (Natural)']), contains('Aria'));
      expect(pickVoiceName(const ['Alex']), 'Alex');
      expect(pickVoiceName(const []), isNull);
      expect(voicePitch, 1.0);
      expect(voiceRate, 1.0);
    });

    test('what is read aloud is short and natural, not the whole list', () {
      const answer = 'Sure, here is what I found.\n\nOn the Leave page, as Employee:\n• Open Leave. The cards show your balance.\n• Press Request leave. Choose the Type.\n• Use the chips to filter.\n• Each request shows a badge.\n• Another long line of detail that goes on and on and on for a while with many words in it.';
      final spoken = spokenVersion(answer, maxChars: 150);
      expect(spoken, startsWith('Sure, here is what I found.'));
      expect(spoken, isNot(contains('•')));
      expect(spoken, endsWith('The rest is on your screen.'));
      expect(spokenVersion('Hello there'), 'Hello there.');
    });
  });
}
