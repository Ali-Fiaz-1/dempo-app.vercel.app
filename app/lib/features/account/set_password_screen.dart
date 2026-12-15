import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/api_client.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import '../auth/auth_layout.dart';
import 'account_api.dart';

/// Opened from the emailed link: `/set-password?token=...` (new account, AUTH-01) or `/reset-password?token=...` (AUTH-05).
class SetPasswordScreen extends ConsumerStatefulWidget {
  const SetPasswordScreen({super.key, required this.token, required this.isNewAccount});

  final String? token;
  final bool isNewAccount;

  @override
  ConsumerState<SetPasswordScreen> createState() => _SetPasswordScreenState();
}

class _SetPasswordScreenState extends ConsumerState<SetPasswordScreen> {
  final _formKey = GlobalKey<FormState>();
  final _password = TextEditingController();
  final _confirm = TextEditingController();
  bool _show = false;
  bool _saving = false;
  bool _done = false;
  String? _error;

  @override
  void dispose() {
    _password.dispose();
    _confirm.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await ref.read(accountApiProvider).resetPassword(widget.token!, _password.text);
      if (mounted) setState(() => _done = true);
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final title = widget.isNewAccount ? 'Create your password' : 'Set a new password';
    final missing = widget.token == null || widget.token!.isEmpty;
    return AuthLayout(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          const Align(alignment: Alignment.centerLeft, child: BrandMark(size: 36)),
          const SizedBox(height: 32),
          if (missing)
            EmptyState(
              compact: true,
              icon: Icons.link_off_rounded,
              color: AppColors.danger,
              title: 'This link is not complete',
              message: 'Open the link from your email again, or ask your administrator to send a new one.',
              action: OutlinedButton(onPressed: () => context.go('/login'), child: const Text('Back to sign in')),
            )
          else if (_done)
            EmptyState(
              compact: true,
              icon: Icons.check_circle_rounded,
              color: AppColors.accent,
              title: 'Your password is set',
              message: 'You can sign in with your email and the new password now.',
              action: FilledButton(onPressed: () => context.go('/login'), child: const Text('Go to sign in')),
            )
          else
            Form(
              key: _formKey,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Text(title, style: context.text.headlineMedium?.copyWith(fontWeight: FontWeight.w700)),
                  const SizedBox(height: 6),
                  Text(
                    widget.isNewAccount ? 'Welcome to DEMPO. Choose a password to finish setting up your account.' : 'Choose a new password for your account.',
                    style: TextStyle(color: c.textSecondary),
                  ),
                  const SizedBox(height: 24),
                  if (_error != null) ...[
                    Container(
                      padding: const EdgeInsets.all(12),
                      decoration: BoxDecoration(
                        color: AppColors.danger.withValues(alpha: 0.10),
                        borderRadius: BorderRadius.circular(AppRadius.md),
                        border: Border.all(color: AppColors.danger.withValues(alpha: 0.4)),
                      ),
                      child: Text(_error!, style: const TextStyle(color: AppColors.danger)),
                    ),
                    const SizedBox(height: 16),
                  ],
                  TextFormField(
                    controller: _password,
                    obscureText: !_show,
                    autofocus: true,
                    decoration: InputDecoration(
                      labelText: 'New password',
                      prefixIcon: const Icon(Icons.lock_outline),
                      suffixIcon: IconButton(
                        tooltip: _show ? 'Hide' : 'Show',
                        icon: Icon(_show ? Icons.visibility_off_outlined : Icons.visibility_outlined),
                        onPressed: () => setState(() => _show = !_show),
                      ),
                    ),
                    validator: (v) => passwordProblem(v ?? ''),
                    onChanged: (_) => setState(() {}),
                  ),
                  const SizedBox(height: 8),
                  _Strength(password: _password.text),
                  const SizedBox(height: 12),
                  TextFormField(
                    controller: _confirm,
                    obscureText: !_show,
                    decoration: const InputDecoration(labelText: 'Repeat the password', prefixIcon: Icon(Icons.lock_reset_outlined)),
                    validator: (v) => v == _password.text ? null : 'The two passwords are not the same.',
                    onFieldSubmitted: (_) => _submit(),
                  ),
                  const SizedBox(height: 22),
                  FilledButton(
                    onPressed: _saving ? null : _submit,
                    child: _saving
                        ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                        : Text(widget.isNewAccount ? 'Create password' : 'Save new password'),
                  ),
                  const SizedBox(height: 8),
                  TextButton(onPressed: () => context.go('/login'), child: const Text('Back to sign in')),
                ],
              ),
            ),
        ],
      ),
    );
  }
}

/// Four small checks that turn green as the password gets better.
class _Strength extends StatelessWidget {
  const _Strength({required this.password});

  final String password;

  @override
  Widget build(BuildContext context) {
    final checks = [
      ('8+ characters', password.length >= 8),
      ('A–Z', RegExp(r'[A-Z]').hasMatch(password)),
      ('a–z', RegExp(r'[a-z]').hasMatch(password)),
      ('0–9', RegExp(r'\d').hasMatch(password)),
    ];
    return Wrap(
      spacing: 8,
      runSpacing: 6,
      children: [for (final (label, ok) in checks) AppBadge(label, color: ok ? AppColors.accent : context.colors.textMuted)],
    );
  }
}
