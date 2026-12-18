import 'dart:js_interop';

@JS('DempoVoice.canListen')
external bool _canListen();

@JS('DempoVoice.canSpeak')
external bool _canSpeak();

@JS('DempoVoice.listen')
external void _listen(JSString lang, JSFunction onText, JSFunction onEnd);

@JS('DempoVoice.stopListening')
external void _stopListening();

@JS('DempoVoice.speak')
external void _speak(JSString text, JSString lang, JSFunction onEnd);

@JS('DempoVoice.stopSpeaking')
external void _stopSpeaking();

bool canListen() {
  try {
    return _canListen();
  } catch (_) {
    return false;
  }
}

bool canSpeak() {
  try {
    return _canSpeak();
  } catch (_) {
    return false;
  }
}

/// Starts the microphone. [onText] gets the words while the person talks; [onEnd] gets '' or an error code (not-allowed, no-speech, ...).
void listen(String lang, void Function(String text, bool isFinal) onText, void Function(String error) onEnd) {
  try {
    _listen(
      lang.toJS,
      ((JSString text, JSBoolean isFinal) => onText(text.toDart, isFinal.toDart)).toJS,
      ((JSString error) => onEnd(error.toDart)).toJS,
    );
  } catch (_) {
    onEnd('unsupported');
  }
}

void stopListening() {
  try {
    _stopListening();
  } catch (_) {}
}

void speak(String text, String lang, void Function() onEnd) {
  try {
    _speak(text.toJS, lang.toJS, (() => onEnd()).toJS);
  } catch (_) {
    onEnd();
  }
}

void stopSpeaking() {
  try {
    _stopSpeaking();
  } catch (_) {}
}
