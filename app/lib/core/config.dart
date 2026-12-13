/// Build-time settings. Override with --dart-define, for example:
///   flutter run -d chrome --dart-define=API_BASE_URL=http://localhost:8000/api/v1
class AppConfig {
  static const appName = 'DEMPO';
  static const appFullName = 'Digital Employee Management & Performance Optimization';

  static const apiBaseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://localhost:8000/api/v1',
  );

  /// Shows the demo account list on the login screen (dummy data only).
  static const showDemoAccounts = bool.fromEnvironment('SHOW_DEMO_ACCOUNTS', defaultValue: true);
}
