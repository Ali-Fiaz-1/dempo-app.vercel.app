import 'dart:convert';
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
external void _speak(JSString text, JSString lang, JSString voiceName, JSNumber pitch, JSNumber rate, JSFunction onEnd);

@JS('DempoVoice.voiceNames')
external JSString _voiceNames(JSString lang);

@JS('DempoVoice.listenWhileSpeaking')
external void _listenWhileSpeaking(JSString lang, JSFunction onHeard);

@JS('DempoVoice.stopListeningWhileSpeaking')
external void _stopListeningWhileSpeaking();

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

/// The names of this device's voices for the language.
List<String> voiceNames(String lang) {
  try {
    return (jsonDecode(_voiceNames(lang.toJS).toDart) as List).cast<String>();
  } catch (_) {
    return const [];
  }
}

void speak(String text, String lang, String voiceName, double pitch, double rate, void Function() onEnd) {
  try {
    _speak(text.toJS, lang.toJS, voiceName.toJS, pitch.toJS, rate.toJS, (() => onEnd()).toJS);
  } catch (_) {
    onEnd();
  }
}

/// Keeps the microphone open while the assistant talks, so the person can cut in.
void listenWhileSpeaking(String lang, void Function(String text, bool isFinal) onHeard) {
  try {
    _listenWhileSpeaking(lang.toJS, ((JSString text, JSBoolean isFinal) => onHeard(text.toDart, isFinal.toDart)).toJS);
  } catch (_) {}
}

void stopListeningWhileSpeaking() {
  try {
    _stopListeningWhileSpeaking();
  } catch (_) {}
}

void stopSpeaking() {
  try {
    _stopSpeaking();
  } catch (_) {}
}
