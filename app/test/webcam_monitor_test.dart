import 'package:dempo_app/features/monitoring/webcam_monitor.dart';
import 'package:flutter_test/flutter_test.dart';

final t0 = DateTime.utc(2026, 12, 16, 9);

WebcamSample at(double x, {double face = 0.25, double roll = 2}) =>
    WebcamSample(present: true, confidence: 0.9, faceWidth: face, noseX: x, noseY: 0.4, roll: roll);

/// Feeds one sample per second; returns the results that came out.
List<MinuteResult> feed(WebcamMonitor m, int seconds, WebcamSample Function(int i) make) {
  final out = <MinuteResult>[];
  for (var i = 0; i < seconds; i++) {
    final r = m.add(t0.add(Duration(seconds: i)), make(i));
    if (r != null) out.add(r);
  }
  return out;
}

void main() {
  test('a minute of moving head is working with good posture', () {
    final out = feed(WebcamMonitor(), 61, (i) => at(0.5 + (i.isEven ? 0.02 : 0)));
    expect(out, hasLength(1));
    expect(out.first.activity, 'working');
    expect(out.first.posture, 'good');
    expect(out.first.toJson()['kind'], 'minute');
  });

  test('sitting too close is bad posture with the reason', () {
    final out = feed(WebcamMonitor(), 61, (i) => at(0.5 + (i.isEven ? 0.02 : 0), face: 0.55));
    expect(out.first.posture, 'bad');
    expect(out.first.reasons, ['too close to the screen']);
  });

  test('a head tilted for most of the minute is bad', () {
    final out = feed(WebcamMonitor(), 61, (i) => at(0.5 + (i.isEven ? 0.02 : 0), roll: 25));
    expect(out.first.reasons, ['head tilted']);
  });

  test('nobody in front of the camera is absent', () {
    final out = feed(WebcamMonitor(), 61, (_) => const WebcamSample(present: false));
    expect(out.first.activity, 'absent');
    expect(out.first.posture, 'uncertain');
  });

  test('a still head turns idle after 3 minutes and inactive after 15 (Annex B)', () {
    final states = feed(WebcamMonitor(), 16 * 60 + 1, (_) => at(0.5)).map((r) => r.activity).toList();
    expect(states.sublist(0, 2), ['working', 'working']);
    expect(states[2], 'idle');
    expect(states[13], 'idle');
    expect(states[14], 'inactive');
  });

  test('moving again ends the still streak', () {
    final out = feed(WebcamMonitor(), 6 * 60 + 1, (i) => i < 4 * 60 ? at(0.5) : at(0.5 + (i.isEven ? 0.02 : 0)));
    expect(out.map((r) => r.activity).toList(), ['working', 'working', 'idle', 'idle', 'working', 'working']);
  });

  test('present in under half of the minute is absent', () {
    final out = feed(WebcamMonitor(), 61, (i) => i < 25 ? at(0.5 + (i.isEven ? 0.02 : 0)) : const WebcamSample(present: false));
    expect(out.first.activity, 'absent');
  });

  test('bad posture needs at least 60 % of the minute', () {
    final half = feed(WebcamMonitor(), 61, (i) => at(0.5 + (i.isEven ? 0.02 : 0), roll: i.isEven ? 25 : 2));
    expect(half.first.posture, 'good');
  });

  test('stopping sends the partial minute only with enough samples', () {
    final short = WebcamMonitor();
    feed(short, 3, (i) => at(0.5 + i * 0.01));
    expect(short.finish(), isNull);
    final long = WebcamMonitor();
    feed(long, 20, (i) => at(0.5 + (i.isEven ? 0.02 : 0)));
    expect(long.finish()?.activity, 'working');
  });
}
