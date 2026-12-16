import 'rtc_bridge.dart';

RtcBridge createRtcBridge() => _NoRtc();

class _NoRtc implements RtcBridge {
  static const _msg = 'Live viewing works in the web app only.';

  @override
  bool get supported => false;

  @override
  Future<CaptureError?> capture(String id, String kind) async => const CaptureError('not_supported', _msg);

  @override
  Future<String?> share(String id, String iceJson,
          {required void Function(String json) onSignal, required void Function(String state) onState, required void Function() onEnded}) async =>
      _msg;

  @override
  String? watch(String id, String iceJson, Object video,
          {required void Function(String json) onSignal, required void Function(String state) onState}) =>
      _msg;

  @override
  Future<String?> receive(String id, String json, void Function(String json) onSignal) async => _msg;

  @override
  void close(String id) {}
}
