import 'dart:js_interop';

import 'package:web/web.dart' as web;

import 'rtc_bridge.dart';

@JS('DempoLive.supported')
external bool _supported();

@JS('DempoLive.capture')
external JSPromise<_Result> _capture(JSString id, JSString kind);

@JS('DempoLive.share')
external JSPromise<_Result> _share(JSString id, JSString ice, JSFunction onSignal, JSFunction onState, JSFunction onEnded);

@JS('DempoLive.watch')
external _Result _watch(JSString id, JSString ice, web.HTMLVideoElement video, JSFunction onSignal, JSFunction onState);

@JS('DempoLive.receive')
external JSPromise<_Result> _receive(JSString id, JSString json, JSFunction onSignal);

@JS('DempoLive.close')
external void _close(JSString id);

extension type _Result._(JSObject _) implements JSObject {
  external bool get ok;
  external String? get error;
  external String? get code;
}

RtcBridge createRtcBridge() => _WebRtc();

String? _err(_Result r) => r.ok ? null : (r.error ?? 'Live viewing failed.');

JSFunction _text(void Function(String) f) => ((JSString s) => f(s.toDart)).toJS;

class _WebRtc implements RtcBridge {
  @override
  bool get supported {
    try {
      return _supported();
    } catch (_) {
      return false; // dempo_live.js not loaded
    }
  }

  @override
  Future<CaptureError?> capture(String id, String kind) async {
    final r = await _capture(id.toJS, kind.toJS).toDart;
    return r.ok ? null : CaptureError(r.code ?? 'other', r.error ?? 'The screen or camera could not be opened.');
  }

  @override
  Future<String?> share(String id, String iceJson,
          {required void Function(String json) onSignal, required void Function(String state) onState, required void Function() onEnded}) async =>
      _err(await _share(id.toJS, iceJson.toJS, _text(onSignal), _text(onState), onEnded.toJS).toDart);

  @override
  String? watch(String id, String iceJson, Object video,
          {required void Function(String json) onSignal, required void Function(String state) onState}) =>
      _err(_watch(id.toJS, iceJson.toJS, video as web.HTMLVideoElement, _text(onSignal), _text(onState)));

  @override
  Future<String?> receive(String id, String json, void Function(String json) onSignal) async =>
      _err(await _receive(id.toJS, json.toJS, _text(onSignal)).toDart);

  @override
  void close(String id) => _close(id.toJS);
}
