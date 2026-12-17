import 'dart:js_interop';

@JS('DempoPush.supported')
external JSBoolean _supported();

@JS('DempoPush.current')
external JSPromise<JSString> _current();

@JS('DempoPush.subscribe')
external JSPromise<JSString> _subscribe(JSString key);

@JS('DempoPush.unsubscribe')
external JSPromise<JSString> _unsubscribe();

/// Web Push (ALRT-08) through web/push/dempo_push.js.
bool pushSupported() {
  try {
    return _supported().toDart;
  } catch (_) {
    return false;
  }
}

Future<String> currentPushEndpoint() async {
  try {
    return (await _current().toDart).toDart;
  } catch (_) {
    return '';
  }
}

Future<String> subscribePush(String publicKey) async {
  try {
    return (await _subscribe(publicKey.toJS).toDart).toDart;
  } catch (e) {
    return '{"ok":false,"error":"Push could not be turned on."}';
  }
}

Future<String> unsubscribePush() async {
  try {
    return (await _unsubscribe().toDart).toDart;
  } catch (_) {
    return '{"ok":false,"error":"Push could not be turned off."}';
  }
}
