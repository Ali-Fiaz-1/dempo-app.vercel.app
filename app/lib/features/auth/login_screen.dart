import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/api_client.dart';
import '../../core/config.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import 'auth_controller.dart';
import 'auth_layout.dart';

final _emailPattern = RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$');

/// Sign-in screen (AUTH-02). Accounts are created by an administrator, so there is no sign-up (D8).
class LoginScreen extends ConsumerStatefulWidget {
  const LoginScreen({super.key});

  @override
  ConsumerState<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends ConsumerState<LoginScreen> {
  final _formKey = GlobalKey<FormState>();
  final _email = TextEditingController();
  final _password = TextEditingController();
  bool _rememberMe = false;
  bool _obscure = true;
  bool _busy = false;
  String? _error;
  String? _mfaToken; // set when the password was right and the account needs its 6-digit code
  final _code = TextEditingController();

  String? _demoBusyEmail; // the demo account being signed in

  static const _demoAccounts = [
    _DemoAccount('admin@dempo.test', 'Super Admin', Icons.verified_user_outlined),
    _DemoAccount('hr@dempo.test', 'HR Manager', Icons.badge_outlined),
    _DemoAccount('manager.lahore@dempo.test', 'Manager', Icons.apartment_outlined),
    _DemoAccount('employee@dempo.test', 'Employee', Icons.person_outline),
  ];

  /// Demo mode: one click signs in as the chosen role with its dummy account.
  Future<void> _demoSignIn(_DemoAccount account) async {
    setState(() {
      _demoBusyEmail = account.email;
      _error = null;
      _email.text = account.email;
      _password.text = AppConfig.demoPassword;
    });
    try {
      final token = await ref.read(authControllerProvider.notifier).login(
            email: account.email,
            password: AppConfig.demoPassword,
            rememberMe: false,
          );
      if (token != null && mounted) setState(() => _mfaToken = token);
    } catch (error) {
      if (mounted) setState(() => _error = friendlyError(error));
    } finally {
      if (mounted) setState(() => _demoBusyEmail = null);
    }
  }

  @override
  void initState() {
    super.initState();
    final auth = ref.read(authControllerProvider);
    if (auth is Unauthenticated) _error = auth.message;
  }

  @override
  void dispose() {
    _email.dispose();
    _password.dispose();
    _code.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final token = await ref.read(authControllerProvider.notifier).login(
            email: _email.text,
            password: _password.text,
            rememberMe: _rememberMe,
          );
      if (token != null && mounted) setState(() => _mfaToken = token);
    } catch (error) {
      if (mounted) setState(() => _error = friendlyError(error));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _submitCode() async {
    final token = _mfaToken;
    if (token == null || _code.text.trim().isEmpty) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await ref.read(authControllerProvider.notifier).loginWithCode(mfaToken: token, code: _code.text, rememberMe: _rememberMe);
    } catch (error) {
      if (mounted) {
        final message = friendlyError(error);
        // After 5 minutes or a locked account the token is no use: go back to the first step.
        final expired = error is ApiException && (error.statusCode == 401 && message.contains('took too long') || error.statusCode == 423);
        setState(() {
          _error = message;
          if (expired) {
            _mfaToken = null;
            _code.clear();
          }
        });
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Widget _codeStep(TextTheme text) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        const Align(alignment: Alignment.centerLeft, child: BrandMark(size: 36)),
        const SizedBox(height: 32),
        Text('Two-step sign-in', style: text.headlineMedium?.copyWith(fontWeight: FontWeight.w700)),
        const SizedBox(height: 6),
        Text('Open your authenticator app and type the 6-digit code for DEMPO. Lost your phone? Type one of your recovery codes.',
            style: text.bodyMedium?.copyWith(color: context.colors.textSecondary)),
        const SizedBox(height: 24),
        if (_error != null) ...[
          _ErrorBanner(message: _error!),
          const SizedBox(height: 16),
        ],
        TextField(
          controller: _code,
          autofocus: true,
          keyboardType: TextInputType.visiblePassword,
          autofillHints: const [AutofillHints.oneTimeCode],
          textInputAction: TextInputAction.done,
          onSubmitted: (_) => _busy ? null : _submitCode(),
          decoration: const InputDecoration(labelText: 'Code', prefixIcon: Icon(Icons.pin_outlined)),
        ),
        const SizedBox(height: 20),
        FilledButton(
          onPressed: _busy ? null : _submitCode,
          child: _busy
              ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
              : const Text('Verify'),
        ),
        const SizedBox(height: 8),
        TextButton(
          onPressed: _busy
              ? null
              : () => setState(() {
                    _mfaToken = null;
                    _code.clear();
                    _error = null;
                  }),
          child: const Text('Back'),
        ),
      ],
    );
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    if (_mfaToken != null) return AuthLayout(child: _codeStep(text));
    return AuthLayout(
      child: Form(
        key: _formKey,
        child: AutofillGroup(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              const Align(alignment: Alignment.centerLeft, child: BrandMark(size: 36)),
              const SizedBox(height: 32),
              Text('Welcome back', style: text.headlineMedium?.copyWith(fontWeight: FontWeight.w700)),
              const SizedBox(height: 6),
              Text('Sign in to continue to your dashboard.', style: text.bodyMedium?.copyWith(color: context.colors.textSecondary)),
              const SizedBox(height: 28),
              if (_error != null) ...[
                _ErrorBanner(message: _error!),
                const SizedBox(height: 16),
              ],
              TextFormField(
                controller: _email,
                keyboardType: TextInputType.emailAddress,
                autofillHints: const [AutofillHints.email, AutofillHints.username],
                textInputAction: TextInputAction.next,
                decoration: const InputDecoration(labelText: 'Email', prefixIcon: Icon(Icons.mail_outline)),
                validator: (value) {
                  if (value == null || value.trim().isEmpty) return 'Enter your email.';
                  if (!_emailPattern.hasMatch(value.trim())) return 'Enter a valid email address.';
                  return null;
                },
              ),
              const SizedBox(height: 16),
              TextFormField(
                controller: _password,
                obscureText: _obscure,
                autofillHints: const [AutofillHints.password],
                textInputAction: TextInputAction.done,
                onFieldSubmitted: (_) => _busy ? null : _submit(),
                decoration: InputDecoration(
                  labelText: 'Password',
                  prefixIcon: const Icon(Icons.lock_outline),
                  suffixIcon: IconButton(
                    tooltip: _obscure ? 'Show password' : 'Hide password',
                    icon: Icon(_obscure ? Icons.visibility_outlined : Icons.visibility_off_outlined),
                    onPressed: () => setState(() => _obscure = !_obscure),
                  ),
                ),
                validator: (value) => value == null || value.isEmpty ? 'Enter your password.' : null,
              ),
              const SizedBox(height: 8),
              Row(
                children: [
                  Checkbox(value: _rememberMe, onChanged: (v) => setState(() => _rememberMe = v ?? false)),
                  GestureDetector(
                    onTap: () => setState(() => _rememberMe = !_rememberMe),
                    child: const Text('Remember me'),
                  ),
                  const Spacer(),
                  TextButton(onPressed: () => context.go('/forgot-password'), child: const Text('Forgot password?')),
                ],
              ),
              const SizedBox(height: 12),
              FilledButton(
                onPressed: _busy ? null : _submit,
                child: _busy
                    ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                    : const Text('Sign in'),
              ),
              const SizedBox(height: 20),
              Text(
                'Accounts are created by your administrator.',
                textAlign: TextAlign.center,
                style: text.bodySmall?.copyWith(color: context.colors.textMuted),
              ),
              if (AppConfig.showDemoAccounts) ...[
                const SizedBox(height: 24),
                _DemoAccounts(
                  accounts: _demoAccounts,
                  busyEmail: _demoBusyEmail,
                  enabled: !_busy && _demoBusyEmail == null,
                  onPick: _demoSignIn,
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

class _ErrorBanner extends StatelessWidget {
  const _ErrorBanner({required this.message});

  final String message;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: AppColors.danger.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: AppColors.danger.withValues(alpha: 0.4)),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Icon(Icons.error_outline, color: AppColors.danger, size: 20),
          const SizedBox(width: 10),
          Expanded(child: Text(message)),
        ],
      ),
    );
  }
}

class _DemoAccount {
  const _DemoAccount(this.email, this.role, this.icon);

  final String email;
  final String role;
  final IconData icon;
}

/// Demo mode panel: one button per role that signs in straight away with dummy data.
class _DemoAccounts extends StatelessWidget {
  const _DemoAccounts({required this.accounts, required this.busyEmail, required this.enabled, required this.onPick});

  final List<_DemoAccount> accounts;
  final String? busyEmail;
  final bool enabled;
  final ValueChanged<_DemoAccount> onPick;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: context.colors.surface,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: context.colors.border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Icon(Icons.bolt_rounded, size: 18, color: AppColors.warning),
              const SizedBox(width: 6),
              const Text('Demo mode', style: TextStyle(fontWeight: FontWeight.w600)),
              const SizedBox(width: 8),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                decoration: BoxDecoration(
                  color: AppColors.warning.withValues(alpha: 0.15),
                  borderRadius: BorderRadius.circular(4),
                ),
                child: const Text('DUMMY DATA', style: TextStyle(color: AppColors.warning, fontSize: 10, fontWeight: FontWeight.w700)),
              ),
            ],
          ),
          const SizedBox(height: 4),
          Text(
            'Sign in with one click as any role.',
            style: TextStyle(color: context.colors.textMuted, fontSize: 12),
          ),
          const SizedBox(height: 10),
          LayoutBuilder(
            builder: (context, constraints) {
              final width = (constraints.maxWidth - 8) / 2;
              return Wrap(
                spacing: 8,
                runSpacing: 8,
                children: [
                  for (final account in accounts)
                    SizedBox(
                      width: width,
                      child: OutlinedButton.icon(
                        key: ValueKey('demo-${account.role}'),
                        onPressed: enabled ? () => onPick(account) : null,
                        style: OutlinedButton.styleFrom(
                          minimumSize: const Size(0, 42),
                          backgroundColor: context.colors.surfaceHigh,
                          alignment: Alignment.centerLeft,
                          padding: const EdgeInsets.symmetric(horizontal: 12),
                        ),
                        icon: busyEmail == account.email
                            ? const SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2))
                            : Icon(account.icon, size: 18),
                        label: Text(account.role, overflow: TextOverflow.ellipsis),
                      ),
                    ),
                ],
              );
            },
          ),
        ],
      ),
    );
  }
}
