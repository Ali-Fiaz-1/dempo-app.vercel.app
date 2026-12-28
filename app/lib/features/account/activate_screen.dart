import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:qr_flutter/qr_flutter.dart';

import '../../core/api_client.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import '../auth/auth_controller.dart';
import '../auth/auth_layout.dart';
import 'account_api.dart';

/// Opened from the e-mailed link: `/activate?token=...`. A new account is activated in three short steps:
/// 1. e-mail address + temporary password (given by the administrator) + the person's own new password,
/// 2. connect the authenticator app (scan the code, type the first 6 digits),
/// 3. save the recovery codes. From then on every sign-in asks for a code.
class ActivateScreen extends ConsumerStatefulWidget {
  const ActivateScreen({super.key, required this.token});

  final String? token;

  @override
  ConsumerState<ActivateScreen> createState() => _ActivateScreenState();
}

class _ActivateScreenState extends ConsumerState<ActivateScreen> {
  final _form1 = GlobalKey<FormState>();
  final _form2 = GlobalKey<FormState>();
  final _email = TextEditingController();
  final _temporary = TextEditingController();
  final _password = TextEditingController();
  final _confirm = TextEditingController();
  final _code = TextEditingController();
  bool _show = false;
  bool _busy = false;
  int _step = 0;
  String? _error;
  String? _secret;
  String? _uri;
  String _name = '';
  List<String> _recovery = const [];
  Map<String, dynamic>? _session;

  @override
  void dispose() {
    for (final c in [_email, _temporary, _password, _confirm, _code]) {
      c.dispose();
    }
    super.dispose();
  }

  Future<void> _next() async {
    if (!_form1.currentState!.validate()) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final d = await ref.read(accountApiProvider).activateStart(token: widget.token!, email: _email.text.trim(), temporaryPassword: _temporary.text);
      if (mounted) {
        setState(() {
          _secret = d['secret'] as String;
          _uri = d['otpauth_uri'] as String;
          _name = d['full_name'] as String? ?? '';
          _step = 1;
        });
      }
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _finish() async {
    if (!_form2.currentState!.validate()) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final d = await ref.read(accountApiProvider).activateComplete(
            token: widget.token!,
            email: _email.text.trim(),
            temporaryPassword: _temporary.text,
            newPassword: _password.text,
            code: _code.text.trim(),
          );
      if (mounted) {
        setState(() {
          _session = d;
          _recovery = (d['recovery_codes'] as List).cast<String>();
          _step = 2;
        });
      }
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _enter() async {
    // Signing in changes the screen (the router sends the person to the dashboard).
    await ref.read(authControllerProvider.notifier).signInWith(_session!);
    if (mounted) context.go('/dashboard');
  }

  Widget _errorBox() => _error == null
      ? const SizedBox.shrink()
      : Container(
          width: double.infinity,
          margin: const EdgeInsets.only(bottom: 16),
          padding: const EdgeInsets.all(12),
          decoration: BoxDecoration(
            color: AppColors.danger.withValues(alpha: 0.10),
            borderRadius: BorderRadius.circular(AppRadius.md),
            border: Border.all(color: AppColors.danger.withValues(alpha: 0.4)),
          ),
          child: Text(_error!, style: const TextStyle(color: AppColors.danger)),
        );

  Widget _stepBar() {
    final c = context.colors;
    const labels = ['Your password', 'Authenticator', 'Recovery codes'];
    return Row(
      children: [
        for (var i = 0; i < labels.length; i++) ...[
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Container(height: 4, decoration: BoxDecoration(color: i <= _step ? AppColors.primary : c.border, borderRadius: BorderRadius.circular(4))),
                const SizedBox(height: 6),
                Text(labels[i], style: TextStyle(fontSize: 11, color: i <= _step ? c.textPrimary : c.textMuted, fontWeight: FontWeight.w600)),
              ],
            ),
          ),
          if (i < labels.length - 1) const SizedBox(width: 8),
        ],
      ],
    );
  }

  Widget _stepOne() {
    final c = context.colors;
    return Form(
      key: _form1,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text('Activate your account', style: context.text.headlineMedium?.copyWith(fontWeight: FontWeight.w700)),
          const SizedBox(height: 6),
          Text(
            'Enter the e-mail address this link was sent to and the temporary password from your administrator. Then choose your own password.',
            style: TextStyle(color: c.textSecondary),
          ),
          const SizedBox(height: 22),
          _errorBox(),
          TextFormField(
            controller: _email,
            keyboardType: TextInputType.emailAddress,
            autofocus: true,
            decoration: const InputDecoration(labelText: 'E-mail address (your user name)', prefixIcon: Icon(Icons.mail_outline)),
            validator: (v) => RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$').hasMatch((v ?? '').trim()) ? null : 'Enter your e-mail address.',
          ),
          const SizedBox(height: 14),
          TextFormField(
            controller: _temporary,
            obscureText: !_show,
            decoration: const InputDecoration(labelText: 'Temporary password', prefixIcon: Icon(Icons.key_outlined)),
            validator: (v) => (v ?? '').isEmpty ? 'Enter the temporary password.' : null,
          ),
          const SizedBox(height: 14),
          TextFormField(
            controller: _password,
            obscureText: !_show,
            decoration: InputDecoration(
              labelText: 'Your new password',
              prefixIcon: const Icon(Icons.lock_outline),
              suffixIcon: IconButton(
                tooltip: _show ? 'Hide' : 'Show',
                icon: Icon(_show ? Icons.visibility_off_outlined : Icons.visibility_outlined),
                onPressed: () => setState(() => _show = !_show),
              ),
            ),
            validator: (v) => passwordProblem(v ?? '') ?? (v == _temporary.text ? 'Choose a different password from the temporary one.' : null),
          ),
          const SizedBox(height: 14),
          TextFormField(
            controller: _confirm,
            obscureText: !_show,
            decoration: const InputDecoration(labelText: 'Repeat your new password', prefixIcon: Icon(Icons.lock_reset_outlined)),
            validator: (v) => v == _password.text ? null : 'The two passwords are not the same.',
            onFieldSubmitted: (_) => _next(),
          ),
          const SizedBox(height: 6),
          Text('8 or more characters with an upper-case letter, a lower-case letter and a number.', style: TextStyle(color: c.textMuted, fontSize: 12)),
          const SizedBox(height: 20),
          FilledButton(
            onPressed: _busy ? null : _next,
            child: _busy ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white)) : const Text('Continue'),
          ),
        ],
      ),
    );
  }

  Widget _stepTwo() {
    final c = context.colors;
    final grouped = (_secret ?? '').replaceAllMapped(RegExp(r'.{4}'), (m) => '${m[0]} ').trim();
    return Form(
      key: _form2,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text('Connect Google Authenticator', style: context.text.headlineMedium?.copyWith(fontWeight: FontWeight.w700)),
          const SizedBox(height: 6),
          Text(
            '${_name.isEmpty ? '' : 'Hello $_name. '}Open the Google Authenticator app on your phone, tap +, choose Scan a QR code and scan this picture.',
            style: TextStyle(color: c.textSecondary),
          ),
          const SizedBox(height: 18),
          _errorBox(),
          Center(
            child: Container(
              padding: const EdgeInsets.all(10),
              decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(AppRadius.md)),
              child: QrImageView(data: _uri ?? '', size: 180, backgroundColor: Colors.white),
            ),
          ),
          const SizedBox(height: 12),
          Text('Cannot scan? Choose "Enter a setup key" and type:', style: TextStyle(color: c.textMuted, fontSize: 12), textAlign: TextAlign.center),
          Wrap(
            alignment: WrapAlignment.center,
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              SelectableText(grouped, style: const TextStyle(fontWeight: FontWeight.w700, letterSpacing: 1.0, fontSize: 13)),
              IconButton(tooltip: 'Copy key', icon: const Icon(Icons.copy, size: 18), onPressed: () => Clipboard.setData(ClipboardData(text: _secret ?? ''))),
            ],
          ),
          const SizedBox(height: 8),
          TextFormField(
            controller: _code,
            keyboardType: TextInputType.number,
            autofocus: true,
            maxLength: 6,
            inputFormatters: [FilteringTextInputFormatter.digitsOnly],
            decoration: const InputDecoration(labelText: '6-digit code from the app', prefixIcon: Icon(Icons.pin_outlined), counterText: ''),
            validator: (v) => (v ?? '').length == 6 ? null : 'Enter the 6 digits.',
            onFieldSubmitted: (_) => _finish(),
          ),
          const SizedBox(height: 18),
          FilledButton(
            onPressed: _busy ? null : _finish,
            child: _busy ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white)) : const Text('Activate my account'),
          ),
          TextButton(onPressed: _busy ? null : () => setState(() => _step = 0), child: const Text('Back')),
        ],
      ),
    );
  }

  Widget _stepThree() {
    final c = context.colors;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text('Your account is active', style: context.text.headlineMedium?.copyWith(fontWeight: FontWeight.w700)),
        const SizedBox(height: 6),
        Text(
          'Save these recovery codes somewhere safe. Each one works once if you lose your phone. They are shown only now.',
          style: TextStyle(color: c.textSecondary),
        ),
        const SizedBox(height: 16),
        Container(
          padding: const EdgeInsets.all(14),
          decoration: BoxDecoration(color: c.surfaceHigh, borderRadius: BorderRadius.circular(AppRadius.md), border: Border.all(color: c.border)),
          child: Wrap(
            spacing: 18,
            runSpacing: 8,
            children: [for (final code in _recovery) SelectableText(code, style: const TextStyle(fontWeight: FontWeight.w700, letterSpacing: 0.8))],
          ),
        ),
        const SizedBox(height: 10),
        OutlinedButton.icon(
          icon: const Icon(Icons.copy, size: 18),
          label: const Text('Copy all codes'),
          onPressed: () {
            Clipboard.setData(ClipboardData(text: _recovery.join('\n')));
            AppToast.show(context, 'Recovery codes copied.', kind: ToastKind.success);
          },
        ),
        const SizedBox(height: 16),
        FilledButton(onPressed: _enter, child: const Text('Continue to DEMPO')),
      ],
    );
  }

  @override
  Widget build(BuildContext context) {
    final missing = widget.token == null || widget.token!.isEmpty;
    return AuthLayout(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          const Align(alignment: Alignment.centerLeft, child: BrandMark(size: 36)),
          const SizedBox(height: 24),
          if (missing)
            EmptyState(
              compact: true,
              icon: Icons.link_off_rounded,
              color: AppColors.danger,
              title: 'This link is not complete',
              message: 'Open the link from your e-mail again, or ask your administrator to send a new one.',
              action: OutlinedButton(onPressed: () => context.go('/login'), child: const Text('Back to sign in')),
            )
          else ...[
            _stepBar(),
            const SizedBox(height: 22),
            if (_step == 0) _stepOne() else if (_step == 1) _stepTwo() else _stepThree(),
          ],
        ],
      ),
    );
  }
}
