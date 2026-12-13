import 'runtime_config_stub.dart' if (dart.library.js_interop) 'runtime_config_web.dart';

/// App settings.
///
/// The API address is chosen in this order:
///   1. --dart-define=API_BASE_URL=... at build time
///   2. window.DEMPO_API_BASE_URL in web/config.js (edit on the server, no rebuild needed)
///   3. http://localhost:8000/api/v1 for local development
class AppConfig {
  static const appName = 'DEMPO';
  static const appFullName = 'Digital Employee Management & Performance Optimization';

  static const _buildApiBaseUrl = String.fromEnvironment('API_BASE_URL');
  static const _localApiBaseUrl = 'http://localhost:8000/api/v1';

  static final String apiBaseUrl =
      _buildApiBaseUrl.isNotEmpty ? _buildApiBaseUrl : (runtimeApiBaseUrl() ?? _localApiBaseUrl);

  /// Shows the demo account list on the login screen (dummy data only).
  static const showDemoAccounts = bool.fromEnvironment('SHOW_DEMO_ACCOUNTS', defaultValue: true);
}
