/// Web Push exists only on the web build; elsewhere these do nothing.
bool pushSupported() => false;

Future<String> currentPushEndpoint() async => '';

/// Asks for permission and subscribes. Returns JSON text: {ok, error, endpoint, p256dh, auth}.
Future<String> subscribePush(String publicKey) async => '{"ok":false,"error":"Push is not available here."}';

Future<String> unsubscribePush() async => '{"ok":true,"endpoint":""}';
