import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/models.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import '../attendance/attendance_api.dart';
import '../auth/auth_controller.dart';
import '../leave/leave_api.dart';
import '../notifications/notifications_api.dart';
import '../shell/navigation.dart';
import 'assistant_api.dart';
import 'voice_logic.dart';
import 'voice_stub.dart' if (dart.library.js_interop) 'voice_web.dart' as voice;

/// Whether the assistant is open. The panel lives in the app shell, so its chat stays while the person moves between pages.
class AssistantOpen extends Notifier<bool> {
  @override
  bool build() => false;

  void toggle() => state = !state;

  void close() => state = false;
}

final assistantOpenProvider = NotifierProvider<AssistantOpen, bool>(AssistantOpen.new);

/// Sits on top of every page in the shell. Closed means hidden, not destroyed: the chat and settings stay.
class AssistantDock extends ConsumerWidget {
  const AssistantDock({super.key, required this.location});

  final String location;

  @override
  Widget build(BuildContext context, WidgetRef ref) => Offstage(offstage: !ref.watch(assistantOpenProvider), child: AssistantPanel(location: location));
}

class _Msg {
  _Msg(this.mine, this.text, {this.actions = const [], this.mode});

  final bool mine;
  final String text;
  final List<AssistantAction> actions;
  final String? mode;
  final handled = <AssistantAction>{}; // each offered action is answered on its own
}

const _languages = {'English': 'en-PK', 'اردو': 'ur-PK'}; // Pakistani English: the voice and the listening use a South Asian accent where the device has one

/// Text and voice help. Questions are answered from the DEMPO manuals; anything it offers to do needs the person's confirmation.
class AssistantPanel extends ConsumerStatefulWidget {
  const AssistantPanel({super.key, required this.location});

  final String location;

  @override
  ConsumerState<AssistantPanel> createState() => _AssistantPanelState();
}

class _AssistantPanelState extends ConsumerState<AssistantPanel> {
  final _input = TextEditingController();
  final _scroll = ScrollController();
  final _messages = <_Msg>[];
  final _timers = <Timer>[];
  List<String> _suggestions = const ['What can I do here?', 'What can I do in DEMPO?', 'How do I request leave?', 'How do I check in?'];
  String _level = 'simple';
  String _language = 'English';
  bool _busy = false;
  bool _listening = false;
  bool _speaking = false;
  bool _readAloud = false;
  bool _handsFree = false; // keeps listening while it talks, so you can cut in; and listens again after each answer
  bool _interrupted = false;
  String _spoken = '';
  bool _showVoice = false;
  DateTime _spokeEndAt = DateTime(2000);
  int _echoSkips = 0;

  bool get _open => ref.read(assistantOpenProvider);

  String get _lang => _languages[_language]!;

  @override
  void initState() {
    super.initState();
    // Browsers load their voice list a moment after the page opens: look again so the voice picker appears.
    for (final ms in [400, 1500]) {
      _timers.add(Timer(Duration(milliseconds: ms), () {
        if (mounted) setState(() {});
      }));
    }
  }

  @override
  void dispose() {
    for (final t in _timers) {
      t.cancel();
    }
    voice.stopListening();
    voice.stopSpeaking();
    _input.dispose();
    _scroll.dispose();
    super.dispose();
  }

  Me? get _me {
    final auth = ref.read(authControllerProvider);
    return auth is Authenticated ? auth.me : null;
  }

  List<String> _routes() {
    final me = _me;
    if (me == null) return const [];
    return [for (final i in allNavItems) if (i.ready && i.visibleFor(me)) i.path];
  }

  void _toEnd() => WidgetsBinding.instance.addPostFrameCallback((_) {
        if (_scroll.hasClients) _scroll.animateTo(_scroll.position.maxScrollExtent, duration: const Duration(milliseconds: 200), curve: Curves.easeOut);
      });

  Future<void> _send([String? text]) async {
    final message = (text ?? _input.text).trim();
    if (message.isEmpty || _busy) return;
    voice.stopSpeaking();
    voice.stopListening();
    final history = [
      for (final m in _messages.where((m) => m.text.isNotEmpty).toList().reversed.take(6).toList().reversed) {'role': m.mine ? 'user' : 'assistant', 'text': m.text.length > 1500 ? m.text.substring(0, 1500) : m.text},
    ];
    setState(() {
      _messages.add(_Msg(true, message));
      _input.clear();
      _busy = true;
      _listening = false;
    });
    _toEnd();
    try {
      final reply = await ref.read(assistantApiProvider).ask(message, history: history, level: _level, routes: _routes(), current: widget.location);
      if (!mounted) return;
      setState(() {
        _messages.add(_Msg(false, reply.answer, actions: reply.actions, mode: reply.mode));
        _suggestions = reply.suggestions;
      });
      if (_readAloud && voice.canSpeak()) _say(reply.answer);
    } catch (e) {
      if (mounted) setState(() => _messages.add(_Msg(false, friendlyError(e))));
    } finally {
      if (mounted) setState(() => _busy = false);
      _toEnd();
    }
  }

  String _chosenVoice() => pickVoiceName(voice.voiceNames(_lang)) ?? '';

  /// Reads a short, natural version of [text] (the full text stays on the screen).
  void _say(String text) {
    final spoken = spokenVersion(text);
    _spoken = spoken;
    _interrupted = false;
    setState(() => _speaking = true);
    if (_handsFree && voice.canListen()) voice.listenWhileSpeaking(_lang, _onCutIn);
    voice.speak(spoken, _lang, _chosenVoice(), voicePitch, voiceRate, () {
      voice.stopListeningWhileSpeaking();
      _spokeEndAt = DateTime.now();
      if (_interrupted || !mounted) return;
      setState(() => _speaking = false);
      // A short pause first, so the microphone does not catch the end of its own sentence.
      if (_handsFree && !_busy) _timers.add(Timer(const Duration(milliseconds: 800), _listenAgain));
    });
  }

  void _listenAgain() {
    if (mounted && _handsFree && _open && !_busy && !_speaking && !_listening) _mic();
  }

  /// While it talks, only a stop word ("stop", "wait", "ruko", "bas") interrupts it. Anything else heard then is most likely its own voice.
  void _onCutIn(String heard, bool isFinal) {
    if (!mounted || _interrupted || !isInterruption(heard, _spoken)) return;
    _interrupted = true;
    voice.stopSpeaking();
    voice.stopListeningWhileSpeaking();
    _spokeEndAt = DateTime.now();
    setState(() => _speaking = false);
    _timers.add(Timer(const Duration(milliseconds: 500), _listenAgain));
  }

  /// Closing the panel ends all voice work: nothing speaks or listens in the background.
  void _silence() {
    voice.stopSpeaking();
    voice.stopListening();
    voice.stopListeningWhileSpeaking();
    _interrupted = true;
    if (mounted) {
      setState(() {
        _speaking = false;
        _listening = false;
        _handsFree = false;
      });
    }
  }

  void _mic() {
    if (!_open && _handsFree) return;
    if (_listening) {
      voice.stopListening();
      return;
    }
    voice.stopSpeaking();
    setState(() {
      _listening = true;
      _speaking = false;
    });
    voice.listen(
      _lang,
      (text, isFinal) {
        if (!mounted) return;
        if (isFinal && _handsFree && DateTime.now().difference(_spokeEndAt).inSeconds < 10 && isEcho(text, _spoken) && _echoSkips < 2) {
          _echoSkips++; // its own voice came back: drop it and listen again
          setState(() => _input.clear());
          _timers.add(Timer(const Duration(milliseconds: 600), _listenAgain));
          return;
        }
        setState(() => _input.text = text);
        if (isFinal) {
          _echoSkips = 0;
          _send(text);
        }
      },
      (error) {
        if (!mounted) return;
        setState(() => _listening = false);
        final problem = switch (error) {
          '' || 'aborted' => null,
          'not-allowed' || 'service-not-allowed' => 'The microphone is blocked. Allow it in the browser address bar, then try again.',
          'no-speech' => _handsFree ? null : 'I did not hear anything. Press the microphone and speak.',
          'unsupported' => 'Voice typing is not available in this browser. Use Chrome or Edge, or type your question.',
          _ => 'The microphone did not work ($error). You can type your question.',
        };
        if (problem != null) showMessage(context, problem, error: true);
      },
    );
  }

  Future<void> _run(_Msg msg, AssistantAction a) async {
    setState(() => msg.handled.add(a));
    try {
      switch (a.type) {
        case 'navigate':
          final route = a.route;
          if (route != null) {
            if (MediaQuery.sizeOf(context).width < 700) ref.read(assistantOpenProvider.notifier).close(); // on a phone the panel would cover the page; the chat is kept
            GoRouter.of(context).go(route);
          }
          return;
        case 'apply_leave':
          await ref.read(leaveApiProvider).create(type: a.leaveType!, start: a.start!, end: a.end!, reason: a.reason);
          _note('Done. Your leave request was sent. You can see it on the Leave page.');
        case 'check_in':
          await ref.read(attendanceApiProvider).checkIn();
          _note('Done. You are checked in.');
        case 'check_out':
          await ref.read(attendanceApiProvider).checkOut();
          _note('Done. You are checked out.');
        case 'mark_notifications_read':
          await ref.read(notificationsApiProvider).markAllRead();
          _note('Done. All notifications are marked as read.');
      }
    } catch (e) {
      _note('That did not work: ${friendlyError(e)}');
    }
  }

  void _note(String text) {
    if (!mounted) return;
    setState(() => _messages.add(_Msg(false, text)));
    _toEnd();
    if (_readAloud && voice.canSpeak()) _say(text);
  }

  @override
  Widget build(BuildContext context) {
    ref.listen(assistantOpenProvider, (_, open) {
      if (!open) _silence(); // closed by the X, the headset button or a page change on a phone
    });
    final c = context.colors;
    final size = MediaQuery.sizeOf(context);
    final phone = size.width < 700;
    final first = (_me?.fullName ?? '').split(' ').first;
    final last = _messages.where((m) => !m.mine && m.mode != null).lastOrNull;
    return Align(
      alignment: phone ? Alignment.center : Alignment.bottomRight,
      child: Padding(
        padding: EdgeInsets.all(phone ? 8 : 20),
        child: Material(
          color: c.surface,
          elevation: 12,
          borderRadius: BorderRadius.circular(AppRadius.lg),
          clipBehavior: Clip.antiAlias,
          child: SizedBox(
            width: phone ? size.width : 440,
            height: phone ? size.height * 0.92 : (size.height * 0.82).clamp(420.0, 700.0),
            child: Column(
              children: [
                Container(
                  padding: const EdgeInsets.fromLTRB(16, 10, 6, 10),
                  color: AppColors.primary,
                  child: Row(
                    children: [
                      const Icon(Icons.support_agent_rounded, color: Colors.white),
                      const SizedBox(width: 10),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            const Text('DEMPO assistant', style: TextStyle(color: Colors.white, fontWeight: FontWeight.w700, fontSize: 16)),
                            Text(
                              last == null ? 'Ask in English, Urdu or Roman Urdu' : (last.mode == 'guide' ? 'Built-in guide' : 'Smart answers from the DEMPO manuals'),
                              style: const TextStyle(color: Colors.white70, fontSize: 12),
                            ),
                          ],
                        ),
                      ),
                      IconButton(
                        tooltip: 'New chat',
                        onPressed: _messages.isEmpty ? null : () => setState(() => _messages.clear()),
                        icon: const Icon(Icons.refresh_rounded, color: Colors.white),
                      ),
                      IconButton(
                        tooltip: 'Close (your chat is kept)',
                        onPressed: () => ref.read(assistantOpenProvider.notifier).close(),
                        icon: const Icon(Icons.close_rounded, color: Colors.white),
                      ),
                    ],
                  ),
                ),
                Padding(
                  padding: const EdgeInsets.fromLTRB(12, 8, 8, 0),
                  child: Row(
                    children: [
                      SegmentedButton<String>(
                        showSelectedIcon: false,
                        style: const ButtonStyle(visualDensity: VisualDensity.compact),
                        segments: const [ButtonSegment(value: 'simple', label: Text('Short')), ButtonSegment(value: 'detailed', label: Text('Detailed'))],
                        selected: {_level},
                        onSelectionChanged: (s) => setState(() => _level = s.first),
                      ),
                      const SizedBox(width: 8),
                      DropdownButton<String>(
                        value: _language,
                        underline: const SizedBox.shrink(),
                        isDense: true,
                        items: [for (final l in _languages.keys) DropdownMenuItem(value: l, child: Text(l))],
                        onChanged: (v) => setState(() => _language = v ?? _language),
                      ),
                      const Spacer(),
                      if (voice.canSpeak())
                        IconButton(
                          tooltip: 'Voice settings',
                          onPressed: () => setState(() => _showVoice = !_showVoice),
                          icon: Icon(Icons.tune_rounded, color: _showVoice ? AppColors.primary : null),
                        ),
                    ],
                  ),
                ),
                if (_showVoice && voice.canSpeak()) _voiceSettings(context),
                Expanded(
                  child: ListView(
                    controller: _scroll,
                    padding: const EdgeInsets.all(12),
                    children: [
                      _bubble(
                        context,
                        _Msg(false, 'Assalam-o-Alaikum${first.isEmpty ? '' : ' $first'}! I can explain every page of DEMPO, step by step. You can type or press the microphone and speak. '
                            'I can also open pages, send a leave request, or check you in or out. I always ask you to confirm first.'),
                      ),
                      for (final m in _messages) ...[_bubble(context, m), for (final a in m.actions) _actionCard(context, m, a)],
                      if (_busy) const Padding(padding: EdgeInsets.all(8), child: Align(alignment: Alignment.centerLeft, child: SizedBox(width: 22, height: 22, child: CircularProgressIndicator(strokeWidth: 2)))),
                      if (!_busy && _suggestions.isNotEmpty && _messages.length < 2)
                        Wrap(spacing: 8, runSpacing: 4, children: [for (final s in _suggestions) ActionChip(label: Text(s), onPressed: () => _send(s))]),
                    ],
                  ),
                ),
                if (_handsFree)
                  Container(
                    margin: const EdgeInsets.fromLTRB(12, 0, 12, 4),
                    padding: const EdgeInsets.only(left: 12),
                    decoration: BoxDecoration(color: AppColors.primary.withValues(alpha: 0.12), borderRadius: BorderRadius.circular(AppRadius.md)),
                    child: Row(
                      children: [
                        const Icon(Icons.record_voice_over_rounded, size: 16, color: AppColors.primary),
                        const SizedBox(width: 8),
                        Expanded(child: Text(_speaking ? 'Speaking. Say "stop" to interrupt.' : (_listening ? 'Listening. Speak now.' : 'Hands-free is on.'), style: TextStyle(fontSize: 13, color: c.textPrimary))),
                        TextButton(onPressed: _silence, child: const Text('Turn off')),
                      ],
                    ),
                  ),
                if (_listening && !_handsFree)
                  const Padding(padding: EdgeInsets.only(bottom: 4), child: Text('Listening... speak now', style: TextStyle(color: AppColors.danger, fontWeight: FontWeight.w600))),
                if (_speaking && !_handsFree)
                  TextButton.icon(
                    onPressed: () {
                      voice.stopSpeaking();
                      setState(() => _speaking = false);
                    },
                    icon: const Icon(Icons.stop_circle_outlined, size: 18),
                    label: const Text('Stop reading'),
                  ),
                Padding(
                  padding: const EdgeInsets.fromLTRB(10, 4, 10, 10),
                  child: Row(
                    children: [
                      Expanded(
                        child: TextField(
                          controller: _input,
                          minLines: 1,
                          maxLines: 3,
                          maxLength: 1000,
                          textInputAction: TextInputAction.send,
                          onSubmitted: (_) => _send(),
                          decoration: InputDecoration(hintText: 'Ask anything about DEMPO...', counterText: '', isDense: true, hintStyle: TextStyle(color: c.textMuted)),
                        ),
                      ),
                      if (voice.canSpeak())
                        IconButton(
                          tooltip: _readAloud ? 'Reading answers aloud: tap to turn off' : 'Read answers aloud',
                          onPressed: () {
                            setState(() => _readAloud = !_readAloud);
                            if (!_readAloud) {
                              voice.stopSpeaking();
                              setState(() => _speaking = false);
                            }
                          },
                          icon: Icon(_readAloud ? Icons.volume_up_rounded : Icons.volume_off_rounded, color: _readAloud ? AppColors.primary : null),
                        ),
                      if (voice.canListen())
                        IconButton.filledTonal(
                          tooltip: _listening ? 'Stop listening' : 'Speak your question',
                          onPressed: _busy ? null : _mic,
                          icon: Icon(_listening ? Icons.stop_rounded : Icons.mic_rounded, color: _listening ? AppColors.danger : null),
                        ),
                      IconButton.filled(tooltip: 'Send', onPressed: _busy ? null : _send, icon: const Icon(Icons.send_rounded)),
                    ],
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _voiceSettings(BuildContext context) {
    final c = context.colors;
    return Container(
      margin: const EdgeInsets.fromLTRB(12, 4, 12, 0),
      padding: const EdgeInsets.all(10),
      decoration: BoxDecoration(color: c.background, border: Border.all(color: c.border), borderRadius: BorderRadius.circular(AppRadius.md)),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(child: Text('Voice: ${_chosenVoice().isEmpty ? 'device default' : _chosenVoice()}', overflow: TextOverflow.ellipsis, style: TextStyle(fontWeight: FontWeight.w600, color: c.textPrimary))),
              TextButton(onPressed: () => _say('Hello, I am your DEMPO assistant. How can I help you?'), child: const Text('Hear it')),
            ],
          ),
          if (_lang.startsWith('ur') && voice.voiceNames(_lang).isEmpty) Text('This device has no Urdu voice, so the default voice reads the answers.', style: TextStyle(fontSize: 12, color: c.textMuted)),
          if (voice.canListen())
            SwitchListTile(
              contentPadding: EdgeInsets.zero,
              dense: true,
              title: const Text('Hands-free conversation'),
              subtitle: const Text('It reads each answer and then listens for your next question. Say "stop" or "ruko" to interrupt it. It turns off when you close the helper.'),
              value: _handsFree,
              onChanged: (v) => setState(() {
                _handsFree = v;
                if (v) _readAloud = true;
              }),
            ),
        ],
      ),
    );
  }

  Widget _bubble(BuildContext context, _Msg m) {
    final c = context.colors;
    return Align(
      alignment: m.mine ? Alignment.centerRight : Alignment.centerLeft,
      child: Container(
        margin: const EdgeInsets.symmetric(vertical: 4),
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 9),
        constraints: const BoxConstraints(maxWidth: 360),
        decoration: BoxDecoration(
          color: m.mine ? AppColors.primary : c.background,
          border: m.mine ? null : Border.all(color: c.border),
          borderRadius: BorderRadius.circular(AppRadius.md),
        ),
        child: m.mine ? Text(m.text, style: const TextStyle(color: Colors.white, height: 1.35)) : _formatted(context, m.text),
      ),
    );
  }

  /// An answer laid out for easy reading: bold headings, real bullet points, and small grey notes.
  Widget _formatted(BuildContext context, String text) {
    final c = context.colors;
    final base = TextStyle(color: c.textPrimary, height: 1.4);
    final rows = <Widget>[];
    for (final raw in text.split('\n')) {
      final line = raw.trim();
      if (line.isEmpty) {
        if (rows.isNotEmpty) rows.add(const SizedBox(height: 8));
      } else if (line.startsWith('• ')) {
        rows.add(Padding(
          padding: const EdgeInsets.only(top: 4),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Padding(padding: EdgeInsets.only(top: 7, right: 8), child: Icon(Icons.circle, size: 6, color: AppColors.primary)),
              Expanded(child: Text(line.substring(2), style: base)),
            ],
          ),
        ));
      } else if (line.endsWith(':') && line.length < 70) {
        rows.add(Text(line.substring(0, line.length - 1), style: base.copyWith(fontWeight: FontWeight.w700)));
      } else if (line.startsWith('That is the short version')) {
        rows.add(Text(line, style: TextStyle(color: c.textMuted, fontSize: 12.5)));
      } else {
        rows.add(Text(line, style: base));
      }
    }
    return Column(crossAxisAlignment: CrossAxisAlignment.start, mainAxisSize: MainAxisSize.min, children: rows);
  }

  Widget _actionCard(BuildContext context, _Msg m, AssistantAction a) {
    final c = context.colors;
    if (a.type == 'navigate') {
      return Align(
        alignment: Alignment.centerLeft,
        child: Padding(
          padding: const EdgeInsets.symmetric(vertical: 2),
          child: ActionChip(avatar: const Icon(Icons.arrow_forward_rounded, size: 16), label: Text(a.label), onPressed: () => _run(m, a)),
        ),
      );
    }
    return Container(
      margin: const EdgeInsets.symmetric(vertical: 4),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(border: Border.all(color: AppColors.primary.withValues(alpha: 0.5)), borderRadius: BorderRadius.circular(AppRadius.md)),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(a.label, style: const TextStyle(fontWeight: FontWeight.w700)),
          const SizedBox(height: 2),
          Text(a.summary, style: TextStyle(color: c.textSecondary)),
          const SizedBox(height: 8),
          if (m.handled.contains(a))
            Text('Handled', style: TextStyle(color: c.textMuted))
          else
            Row(
              children: [
                FilledButton(onPressed: () => _run(m, a), child: Text(a.type == 'navigate' ? 'Open' : 'Confirm')),
                const SizedBox(width: 8),
                TextButton(onPressed: () => setState(() => m.handled.add(a)), child: const Text('Not now')),
              ],
            ),
        ],
      ),
    );
  }
}
