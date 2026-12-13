import 'dart:js_interop';

/// Set in web/config.js: window.DEMPO_API_BASE_URL = "https://.../api/v1";
@JS('DEMPO_API_BASE_URL')
external JSString? get _apiBaseUrl;

String? runtimeApiBaseUrl() {
  try {
    final value = _apiBaseUrl?.toDart.trim();
    return value == null || value.isEmpty ? null : value;
  } catch (_) {
    return null;
  }
}
