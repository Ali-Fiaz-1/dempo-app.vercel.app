/// Pure helpers for the voice features (tested without a browser).
library;

/// The three voice styles. Every device has different voices, so the style also changes pitch and speed.
class VoiceStyle {
  const VoiceStyle(this.label, this.pitch, this.rate);

  final String label;
  final double pitch;
  final double rate;
}

const voiceStyles = [
  VoiceStyle('Woman', 1.1, 0.95),
  VoiceStyle('Man', 0.65, 0.92),
  VoiceStyle('Girl', 1.6, 1.0),
];

List<String> _words(String text) => text.toLowerCase().split(RegExp(r'[^\p{L}\p{N}]+', unicode: true)).where((w) => w.isNotEmpty).toList();

/// True when what the microphone heard is the assistant's own voice coming back through the speakers.
/// [heard] is what the microphone guessed; [spoken] is the answer being read. Most of the heard words being in the answer means echo.
bool isEcho(String heard, String spoken) {
  final h = _words(heard);
  if (h.isEmpty) return true;
  final s = _words(spoken).toSet();
  final hits = h.where(s.contains).length;
  return hits / h.length >= 0.7;
}

/// An interruption needs a real word or two, not a cough: at least 2 words, or one word of 4+ letters.
bool isInterruption(String heard, String spoken) {
  final h = _words(heard);
  if (h.isEmpty || isEcho(heard, spoken)) return false;
  return h.length >= 2 || h.first.length >= 4;
}
