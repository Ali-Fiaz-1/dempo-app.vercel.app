import 'dart:math' as math;

/// One look at the webcam, as numbers (the picture itself never leaves the device).
class WebcamSample {
  const WebcamSample({required this.present, this.confidence = 0, this.faceWidth = 0, this.noseX = 0, this.noseY = 0, this.roll = 0});

  final bool present;
  final double confidence;
  final double faceWidth; // share of the frame width
  final double noseX;
  final double noseY;
  final double roll; // degrees the head is tilted sideways
}

/// What goes to the server for one minute (same fields as the AI service's `minute` events).
class MinuteResult {
  const MinuteResult({
    required this.posture,
    required this.activity,
    required this.confidence,
    required this.reasons,
    required this.capturedAt,
  });

  final String posture; // good | bad | uncertain
  final String activity; // working | idle | inactive | absent
  final double confidence;
  final List<String> reasons;
  final DateTime capturedAt;

  Map<String, dynamic> toJson() => {
        'kind': 'minute',
        'posture': posture,
        'activity': activity,
        'confidence': double.parse(confidence.toStringAsFixed(3)),
        'reasons': reasons,
        'captured_at': capturedAt.toUtc().toIso8601String(),
      };
}

/// Turns webcam samples into one result per minute. A laptop camera sees the face, not the whole body, so posture
/// here means "sitting too close" or "head tilted", and activity comes from how much the head moves. The minute rules
/// follow Annex B: present in at least half of the samples, bad when at least 60 % of them are bad, Idle after 3 still
/// minutes in a row and Inactive after 15 (a still minute before that stays Working).
class WebcamMonitor {
  WebcamMonitor({
    this.minuteSeconds = 60,
    this.minSamples = 5,
    this.absentRatio = 0.5,
    this.workingMotion = 0.03,
    this.idleAfterMinutes = 3,
    this.inactiveAfterMinutes = 15,
    this.tooCloseFaceWidth = 0.45,
    this.maxRoll = 15,
    this.badRatio = 0.6,
  });

  final int minuteSeconds;
  final int minSamples;
  final double absentRatio;
  final double workingMotion;
  final int idleAfterMinutes;
  final int inactiveAfterMinutes;
  final double tooCloseFaceWidth;
  final double maxRoll;
  final double badRatio;

  DateTime? _start;
  DateTime? _last;
  WebcamSample? _previous;
  int _samples = 0;
  int _present = 0;
  int _bad = 0;
  int _still = 0; // still minutes in a row; kept across minutes
  final _motions = <double>[];
  final _confidences = <double>[];
  final _reasons = <String, int>{};

  /// Adds a sample. Returns the result of the minute that just ended, if one did.
  MinuteResult? add(DateTime now, WebcamSample sample) {
    MinuteResult? finished;
    if (_start != null && now.difference(_start!).inSeconds >= minuteSeconds) finished = _close();
    _start ??= now;
    _last = now;
    _samples++;
    if (sample.present) {
      _present++;
      _confidences.add(sample.confidence);
      final reasons = [
        if (sample.faceWidth > tooCloseFaceWidth) 'too close to the screen',
        if (sample.roll > maxRoll) 'head tilted',
      ];
      if (reasons.isNotEmpty) _bad++;
      for (final r in reasons) {
        _reasons[r] = (_reasons[r] ?? 0) + 1;
      }
      final before = _previous;
      if (before != null && before.present && sample.faceWidth > 0) {
        _motions.add(math.sqrt(math.pow(sample.noseX - before.noseX, 2) + math.pow(sample.noseY - before.noseY, 2)) / sample.faceWidth);
      }
    }
    _previous = sample;
    return finished;
  }

  /// The camera was stopped: the result of the minute so far, if it has enough samples.
  MinuteResult? finish() => _samples >= minSamples ? _close() : _reset();

  MinuteResult? _reset() {
    _start = _last = null;
    _previous = null;
    _samples = _present = _bad = 0;
    _motions.clear();
    _confidences.clear();
    _reasons.clear();
    return null;
  }

  MinuteResult? _close() {
    final at = _last ?? DateTime.now();
    final samples = _samples, present = _present, bad = _bad;
    final motion = _motions.isEmpty ? null : _motions.reduce((a, b) => a + b) / _motions.length;
    final confidence = _confidences.isEmpty ? 0.0 : _confidences.reduce((a, b) => a + b) / _confidences.length;
    final top = (_reasons.entries.toList()..sort((a, b) => b.value.compareTo(a.value))).take(3).map((e) => e.key).toList();
    _reset();
    if (samples == 0) return null;
    final String activity;
    if (present / samples < absentRatio) {
      activity = 'absent';
      _still = 0;
    } else if (motion != null && motion >= workingMotion) {
      activity = 'working';
      _still = 0;
    } else {
      if (motion != null) _still++; // not measurable: the streak neither grows nor breaks
      activity = _still >= inactiveAfterMinutes
          ? 'inactive'
          : _still >= idleAfterMinutes
              ? 'idle'
              : 'working';
    }
    if (activity == 'absent') {
      return MinuteResult(posture: 'uncertain', activity: activity, confidence: 0, reasons: const [], capturedAt: at);
    }
    final isBad = present > 0 && bad / present >= badRatio;
    return MinuteResult(
      posture: isBad ? 'bad' : 'good',
      activity: activity,
      confidence: confidence,
      reasons: isBad ? top : const [],
      capturedAt: at,
    );
  }
}
