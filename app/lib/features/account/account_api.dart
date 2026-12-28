import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/providers.dart';

/// Password and profile calls (AUTH-05, AUTH-06, AUTH-11).
class AccountApi {
  AccountApi(this._api);

  final ApiClient _api;

  Future<void> forgotPassword(String email) => _api.post('/auth/forgot-password', data: {'email': email});

  Future<String> resetPassword(String token, String newPassword) async {
    final data = await _api.post('/auth/reset-password', data: {'token': token, 'new_password': newPassword}) as Map<String, dynamic>;
    return data['detail'] as String;
  }

  /// Activation link, step 1: returns the key for the authenticator app (and the person's name).
  Future<Map<String, dynamic>> activateStart({required String token, required String email, required String temporaryPassword}) async =>
      await _api.post('/auth/activate/start', data: {'token': token, 'email': email, 'temporary_password': temporaryPassword}) as Map<String, dynamic>;

  /// Step 2: own password + first code. Returns the tokens, the user and the recovery codes.
  Future<Map<String, dynamic>> activateComplete({
    required String token,
    required String email,
    required String temporaryPassword,
    required String newPassword,
    required String code,
  }) async =>
      await _api.post('/auth/activate/complete', data: {
        'token': token,
        'email': email,
        'temporary_password': temporaryPassword,
        'new_password': newPassword,
        'code': code,
      }) as Map<String, dynamic>;

  Future<void> changePassword(String current, String next) =>
      _api.post('/auth/change-password', data: {'current_password': current, 'new_password': next});

  Future<Map<String, dynamic>> updateProfile({String? fullName, String? phone, String? nickname}) async {
    final body = {
      'full_name': ?fullName,
      if (phone != null) 'phone': phone.isEmpty ? null : phone,
      if (nickname != null) 'nickname': nickname.isEmpty ? null : nickname,
    };
    return await _api.patch('/auth/me', data: body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> setPhoto(String dataUrl) async => await _api.put('/auth/me/photo', data: {'image': dataUrl}) as Map<String, dynamic>;

  Future<Map<String, dynamic>> removePhoto() async => await _api.delete('/auth/me/photo') as Map<String, dynamic>;

  /// Two-step sign-in: start (returns the key to type into the authenticator app), turn on with a first code, turn off.
  Future<String> mfaSetup() async => ((await _api.post('/auth/mfa/setup')) as Map<String, dynamic>)['secret'] as String;

  Future<List<String>> mfaEnable(String code) async =>
      (((await _api.post('/auth/mfa/enable', data: {'code': code})) as Map<String, dynamic>)['recovery_codes'] as List).cast<String>();

  Future<void> mfaDisable(String password, String code) => _api.post('/auth/mfa/disable', data: {'password': password, 'code': code});

  Future<List<int>> myData() => _api.download('/auth/me/data');

  Future<String> monitoringNotice() async => ((await _api.get('/auth/monitoring-notice')) as Map<String, dynamic>)['text'] as String;

  Future<void> acceptMonitoringNotice() => _api.post('/auth/accept-monitoring-notice');
}

final accountApiProvider = Provider<AccountApi>((ref) => AccountApi(ref.watch(apiClientProvider)));

/// Rules from the server: 8+ characters with an upper-case letter, a lower-case letter and a digit.
String? passwordProblem(String value) {
  if (value.length < 8) return 'Use at least 8 characters.';
  if (!RegExp(r'[A-Z]').hasMatch(value)) return 'Add an upper-case letter.';
  if (!RegExp(r'[a-z]').hasMatch(value)) return 'Add a lower-case letter.';
  if (!RegExp(r'\d').hasMatch(value)) return 'Add a number.';
  return null;
}
