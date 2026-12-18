/// Voice exists only on the web build; elsewhere (tests) it is switched off.
bool canListen() => false;

bool canSpeak() => false;

void listen(String lang, void Function(String text, bool isFinal) onText, void Function(String error) onEnd) => onEnd('unsupported');

void stopListening() {}

void speak(String text, String lang, void Function() onEnd) => onEnd();

void stopSpeaking() {}
