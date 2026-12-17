import 'dart:js_interop';

import 'package:web/web.dart' as web;

/// Browser notifications (ALRT-08) for people who allow them: shown while the app is open in a tab.
bool browserAlertsSupported() => true;

/// 'default' (not asked yet), 'granted' or 'denied'.
String browserAlertPermission() {
  try {
    return web.Notification.permission;
  } catch (_) {
    return 'unsupported';
  }
}

Future<String> requestBrowserAlertPermission() async {
  try {
    return (await web.Notification.requestPermission().toDart).toDart;
  } catch (_) {
    return 'unsupported';
  }
}

void showBrowserAlert(String title, String body) {
  try {
    if (web.Notification.permission == 'granted') {
      web.Notification(title, web.NotificationOptions(body: body, icon: 'icons/Icon-192.png'));
    }
  } catch (_) {
    // Some phones only allow notifications from a service worker; the in-app bell still shows the alert.
  }
}
