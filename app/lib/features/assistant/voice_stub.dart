/// Voice exists only on the web build; elsewhere (tests) it is switched off.
bool canListen() => false;

bool canSpeak() => false;

void listen(String lang, void Function(String text, bool isFinal) onText, void Function(String error) onEnd) => onEnd('unsupported');

void stopListening() {}

List<String> voiceNames(String lang) => const [];

void speak(String text, String lang, String voiceName, double pitch, double rate, void Function() onEnd) => onEnd();

void stopSpeaking() {}

void listenWhileSpeaking(String lang, void Function(String text, bool isFinal) onHeard) {}

void stopListeningWhileSpeaking() {}
