import 'package:dio/dio.dart';

import 'config.dart';
import 'token_storage.dart';

/// An error from the API, with a message that can be shown to the user.
class ApiException implements Exception {
  ApiException(this.message, {this.statusCode});

  final String message;
  final int? statusCode;

  @override
  String toString() => message;
}

String friendlyError(Object error) => error is ApiException ? error.message : 'Something went wrong. Please try again.';

/// HTTP client for the DEMPO API. Adds the access token to every request and
/// refreshes it once when the server answers 401 (AUTH-02).
class ApiClient {
  ApiClient(this._storage, {required this.onSessionExpired}) {
    _dio = Dio(_options());
    _dio.interceptors.add(
      QueuedInterceptorsWrapper(
        onRequest: (options, handler) {
          final token = _storage.accessToken;
          if (token != null && options.headers['Authorization'] == null) {
            options.headers['Authorization'] = 'Bearer $token';
          }
          handler.next(options);
        },
        onError: (error, handler) async {
          final options = error.requestOptions;
          final isAuthCall = options.path.startsWith('/auth/login') || options.path.startsWith('/auth/refresh');
          if (error.response?.statusCode != 401 || isAuthCall || options.extra['retried'] == true) {
            return handler.next(error);
          }
          if (await _refreshTokens()) {
            options.extra['retried'] = true;
            options.headers['Authorization'] = 'Bearer ${_storage.accessToken}';
            try {
              return handler.resolve(await _dio.fetch(options));
            } on DioException catch (retryError) {
              return handler.next(retryError);
            }
          }
          onSessionExpired();
          handler.next(error);
        },
      ),
    );
  }

  final TokenStorage _storage;
  final void Function() onSessionExpired;
  late final Dio _dio;

  static BaseOptions _options() => BaseOptions(
        baseUrl: AppConfig.apiBaseUrl,
        connectTimeout: const Duration(seconds: 15),
        receiveTimeout: const Duration(seconds: 30),
        contentType: Headers.jsonContentType,
      );

  Future<bool> _refreshTokens() async {
    final refresh = _storage.refreshToken;
    if (refresh == null) return false;
    try {
      final response = await Dio(_options()).post<Map<String, dynamic>>(
        '/auth/refresh',
        data: {'refresh_token': refresh},
      );
      final data = response.data!;
      await _storage.save(accessToken: data['access_token'] as String, refreshToken: data['refresh_token'] as String);
      return true;
    } on DioException {
      return false;
    }
  }

  Future<dynamic> get(String path, {Map<String, dynamic>? query}) =>
      _send(() => _dio.get(path, queryParameters: _clean(query)));

  Future<dynamic> post(String path, {Object? data}) => _send(() => _dio.post(path, data: data));

  Future<dynamic> patch(String path, {Object? data}) => _send(() => _dio.patch(path, data: data));

  Future<dynamic> put(String path, {Object? data}) => _send(() => _dio.put(path, data: data));

  Future<dynamic> delete(String path) => _send(() => _dio.delete(path));

  /// Upload one file as multipart form data (documents, imports).
  Future<dynamic> upload(String path, {required String fileName, required List<int> bytes, Map<String, dynamic>? fields, Map<String, dynamic>? query}) {
    final form = FormData.fromMap({
      ...?fields,
      'file': MultipartFile.fromBytes(bytes, filename: fileName),
    });
    return _send(() => _dio.post(path, data: form, queryParameters: _clean(query), options: Options(contentType: 'multipart/form-data')));
  }

  /// Download a file (documents, templates) as bytes.
  Future<List<int>> download(String path) async {
    try {
      final response = await _dio.get<List<int>>(path, options: Options(responseType: ResponseType.bytes));
      return response.data ?? const [];
    } on DioException catch (error) {
      throw _toApiException(error);
    }
  }

  static Map<String, dynamic>? _clean(Map<String, dynamic>? query) {
    if (query == null) return null;
    return Map.fromEntries(query.entries.where((e) => e.value != null && e.value.toString().isNotEmpty));
  }

  Future<dynamic> _send(Future<Response<dynamic>> Function() call) async {
    try {
      final response = await call();
      return response.data;
    } on DioException catch (error) {
      throw _toApiException(error);
    }
  }

  static ApiException _toApiException(DioException error) {
    final response = error.response;
    if (response == null) {
      return ApiException('Cannot reach the server. Check your connection and try again.');
    }
    final status = response.statusCode;
    final data = response.data;
    String? message;
    if (data is Map && data['detail'] != null) {
      final detail = data['detail'];
      if (detail is String) {
        message = detail;
      } else if (detail is List && detail.isNotEmpty) {
        // FastAPI validation errors: [{loc: [...], msg: "..."}]
        message = detail.map((d) {
          if (d is Map) {
            final loc = (d['loc'] as List?)?.where((p) => p != 'body' && p != 'query').join('.');
            final msg = (d['msg'] as String? ?? '').replaceFirst('Value error, ', '');
            return loc == null || loc.isEmpty ? msg : '$loc: $msg';
          }
          return d.toString();
        }).join('\n');
      }
    }
    message ??= switch (status) {
      403 => 'You do not have permission to do this.',
      404 => 'Not found.',
      _ => 'Server error ($status). Please try again.',
    };
    return ApiException(message, statusCode: status);
  }
}
