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

  test('a frozen head is inactive and a slightly moving one is idle', () {
    expect(feed(WebcamMonitor(), 61, (_) => at(0.5)).first.activity, 'inactive');
    expect(feed(WebcamMonitor(), 61, (i) => at(0.5 + (i.isEven ? 0.004 : 0))).first.activity, 'idle');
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
