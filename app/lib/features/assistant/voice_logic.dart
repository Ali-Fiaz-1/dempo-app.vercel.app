/// Pure helpers for the voice features (tested without a browser).
library;

/// One voice, at a normal pitch and speed. The device's best natural voice for the language is used when it has one.
const voicePitch = 1.0;
const voiceRate = 1.0;

const _preferred = ['pakistan', 'natural', 'neural', 'online', 'heera', 'neerja', 'ravi', 'prabhat', 'india', 'aria', 'jenny', 'zira', 'samantha', 'google uk english female', 'google us english', 'hazel'];

/// The clearest voice on the device for the language: natural/neural ones first, then the familiar clear ones, else the first.
String? pickVoiceName(List<String> names) {
  for (final hint in _preferred) {
    for (final n in names) {
      if (n.toLowerCase().contains(hint)) return n;
    }
  }
  return names.isEmpty ? null : names.first;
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
/// [heard] is what the microphone guessed; [spoken] is the answer being read. Speech recognition mishears a little
/// ("here is" becomes "here's"), so half of the heard words being in the answer already means echo.
bool isEcho(String heard, String spoken) {
  final h = _words(heard);
  if (h.isEmpty) return true;
  final s = _words(spoken).toSet();
  final hits = h.where(s.contains).length;
  return hits / h.length >= 0.5;
}

/// Words that stop the assistant while it is talking (English, Urdu and Roman Urdu).
const stopWords = {'stop', 'wait', 'pause', 'enough', 'quiet', 'ruko', 'ruk', 'bas', 'chup', 'theher', 'thehro'};

/// While the assistant talks, only a clear stop word interrupts it. Anything else the microphone hears then is most likely
/// its own voice, and treating that as a question makes it answer itself in a loop.
bool isInterruption(String heard, String spoken) {
  final s = _words(spoken).toSet();
  return _words(heard).any((w) => stopWords.contains(w) && !s.contains(w));
}
