import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/models.dart';
import '../../core/providers.dart';

sealed class AuthState {
  const AuthState();
}

/// Checking a saved session when the app starts.
class AuthLoading extends AuthState {
  const AuthLoading();
}

class Unauthenticated extends AuthState {
  const Unauthenticated({this.message});

  /// Shown on the login screen, e.g. after the session expired.
  final String? message;
}

class Authenticated extends AuthState {
  const Authenticated(this.me);

  final Me me;
}

class AuthController extends Notifier<AuthState> {
  @override
  AuthState build() {
    Future.microtask(_restoreSession);
    return const AuthLoading();
  }

  ApiClient get _api => ref.read(apiClientProvider);

  Future<void> _restoreSession() async {
    final storage = ref.read(tokenStorageProvider);
    if (!storage.hasSession) {
      state = const Unauthenticated();
      return;
    }
    try {
      final data = await _api.get('/auth/me') as Map<String, dynamic>;
      state = Authenticated(Me.fromJson(data));
    } catch (_) {
      await storage.clear();
      state = const Unauthenticated();
    }
  }

  /// Throws [ApiException] with a message for the login form. Returns a token when this account has two-step
  /// sign-in: the form then asks for the code and calls [loginWithCode]. Returns null once signed in.
  Future<String?> login({required String email, required String password, required bool rememberMe}) async {
    final data = await _api.post('/auth/login', data: {
      'email': email.trim(),
      'password': password,
      'remember_me': rememberMe,
    }) as Map<String, dynamic>;
    if (data['mfa_required'] == true) return data['mfa_token'] as String;
    await _finishLogin(data);
    return null;
  }

  Future<void> loginWithCode({required String mfaToken, required String code, required bool rememberMe}) async {
    final data = await _api.post('/auth/mfa/login', data: {'mfa_token': mfaToken, 'code': code.trim(), 'remember_me': rememberMe}) as Map<String, dynamic>;
    await _finishLogin(data);
  }

  /// The activation link signs the person in with the tokens it returns.
  Future<void> signInWith(Map<String, dynamic> data) => _finishLogin(data);

  Future<void> _finishLogin(Map<String, dynamic> data) async {
    await ref.read(tokenStorageProvider).save(
          accessToken: data['access_token'] as String,
          refreshToken: data['refresh_token'] as String,
        );
    state = Authenticated(Me.fromJson(data['user'] as Map<String, dynamic>));
  }

  Future<void> logout() async {
    final storage = ref.read(tokenStorageProvider);
    final refresh = storage.refreshToken;
    if (refresh != null) {
      try {
        await _api.post('/auth/logout', data: {'refresh_token': refresh});
      } catch (_) {
        // Signing out locally is enough if the server cannot be reached.
      }
    }
    await storage.clear();
    state = const Unauthenticated();
  }

  /// After the monitoring notice was accepted (AUTH-11) the gate opens without another sign-in.
  void noticeAccepted() {
    final current = state;
    if (current is Authenticated) state = Authenticated(current.me.withNoticeAccepted());
  }

  void profileChanged(Me me) {
    if (state is Authenticated) state = Authenticated(me);
  }

  void sessionExpired() {
    if (state is! Authenticated) return;
    ref.read(tokenStorageProvider).clear();
    state = const Unauthenticated(message: 'You were signed out. Please sign in again.');
  }
}

final authControllerProvider = NotifierProvider<AuthController, AuthState>(AuthController.new);

/// The signed-in user. Only use inside screens that require sign-in.
final currentUserProvider = Provider<Me>((ref) {
  final auth = ref.watch(authControllerProvider);
  if (auth is Authenticated) return auth.me;
  throw StateError('No signed-in user');
});
