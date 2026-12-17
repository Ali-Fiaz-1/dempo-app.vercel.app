/// Browser notifications (ALRT-08) exist only on the web build; elsewhere these do nothing.
bool browserAlertsSupported() => false;

String browserAlertPermission() => 'unsupported';

Future<String> requestBrowserAlertPermission() async => 'unsupported';

void showBrowserAlert(String title, String body) {}
