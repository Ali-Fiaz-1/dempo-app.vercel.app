/// Pure helpers for the voice features (tested without a browser).
library;

/// The three voice styles. Each one prefers a real voice of that kind on the device and keeps the pitch natural
/// (a high pitch sounds like a cartoon), so the difference comes from the voice itself.
class VoiceStyle {
  const VoiceStyle(this.label, this.pitch, this.rate, {required this.female});

  final String label;
  final double pitch;
  final double rate;
  final bool female;
}

const voiceStyles = [
  VoiceStyle('Woman', 1.0, 1.0, female: true),
  VoiceStyle('Man', 0.95, 0.97, female: false),
  VoiceStyle('Girl', 1.12, 1.04, female: true),
];

const _femaleHints = ['female', 'woman', 'zira', 'samantha', 'hazel', 'susan', 'jenny', 'aria', 'karen', 'victoria', 'heera', 'sara', 'linda', 'catherine', 'moira', 'tessa', 'fiona', 'ava', 'emma', 'libby', 'sonia', 'natasha', 'allison', 'joanna', 'salli', 'kendra'];
const _maleHints = ['male', 'david', 'mark', 'guy', 'daniel', 'alex', 'george', 'james', 'ryan', 'richard', 'fred', 'tom', 'thomas', 'ravi', 'brian', 'eric', 'joey', 'matthew', 'justin', 'liam', 'oliver'];

/// The device voice that best fits a style, or null when the device has none of that kind (the browser's default is used).
String? pickVoiceName(List<String> names, VoiceStyle style) {
  bool isFemale(String n) => _femaleHints.any(n.toLowerCase().contains);
  bool isMale(String n) => !n.toLowerCase().contains('female') && _maleHints.any(n.toLowerCase().contains);
  for (final n in names) {
    if (style.female ? isFemale(n) : isMale(n)) return n;
  }
  return null;
}

/// What is read aloud: a short, natural version of the answer. The full text stays on the screen.
String spokenVersion(String text, {int maxChars = 360}) {
  final parts = <String>[];
  for (var line in text.split('\n')) {
    line = line.replaceFirst(RegExp(r'^\s*(?:[-•*]|\d+[.)])\s*'), '').trim();
    if (line.isEmpty) continue;
    if (!RegExp(r'[.!?:]$').hasMatch(line)) line = '$line.';
    parts.add(line.replaceAll(RegExp(r':$'), '.'));
  }
  var out = parts.join(' ').replaceAll(RegExp(r'\s+'), ' ');
  if (out.length <= maxChars) return out;
  final cut = out.substring(0, maxChars);
  final end = cut.lastIndexOf(RegExp(r'[.!?]'));
  out = end > 80 ? cut.substring(0, end + 1) : cut;
  return '$out The rest is on your screen.';
}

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
