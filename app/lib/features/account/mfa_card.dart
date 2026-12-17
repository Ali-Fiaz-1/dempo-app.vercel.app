import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/models.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import '../auth/auth_controller.dart';
import 'account_api.dart';

/// "Two-step sign-in" card on My profile: turn the authenticator-app code on or off.
class MfaCard extends ConsumerWidget {
  const MfaCard({super.key, required this.me});

  final Me me;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final c = context.colors;
    final on = me.mfaEnabled;
    return SectionCard(
      title: 'Two-step sign-in',
      subtitle: 'After your password, sign-in asks for a 6-digit code from an authenticator app on your phone.',
      child: Row(
        children: [
          Icon(on ? Icons.verified_user_rounded : Icons.shield_outlined, color: on ? AppColors.accent : c.textMuted),
          const SizedBox(width: 12),
          Expanded(
            child: Text(on ? 'On' : 'Off', style: const TextStyle(fontWeight: FontWeight.w600)),
          ),
          if (on)
            OutlinedButton(
              onPressed: () async {
                final done = await showDialog<bool>(context: context, builder: (_) => const _TurnOffDialog());
                if (done == true) {
                  ref.read(authControllerProvider.notifier).profileChanged(me.withMfa(false));
                  if (context.mounted) AppToast.show(context, 'Two-step sign-in is off.', kind: ToastKind.success);
                }
              },
              child: const Text('Turn off'),
            )
          else
            FilledButton.tonal(
              onPressed: () async {
                final done = await showDialog<bool>(context: context, barrierDismissible: false, builder: (_) => const _TurnOnDialog());
                if (done == true) ref.read(authControllerProvider.notifier).profileChanged(me.withMfa(true));
              },
              child: const Text('Turn on'),
            ),
        ],
      ),
    );
  }
}

class _TurnOnDialog extends ConsumerStatefulWidget {
  const _TurnOnDialog();

  @override
  ConsumerState<_TurnOnDialog> createState() => _TurnOnDialogState();
}

class _TurnOnDialogState extends ConsumerState<_TurnOnDialog> {
  final _code = TextEditingController();
  String? _secret;
  List<String>? _recovery;
  String? _error;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    _begin();
  }

  @override
  void dispose() {
    _code.dispose();
    super.dispose();
  }

  Future<void> _begin() async {
    try {
      final secret = await ref.read(accountApiProvider).mfaSetup();
      if (mounted) setState(() => _secret = secret);
    } catch (e) {
      if (mounted) setState(() => _error = friendlyError(e));
    }
  }

  Future<void> _enable() async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final codes = await ref.read(accountApiProvider).mfaEnable(_code.text);
      if (mounted) setState(() => _recovery = codes);
    } catch (e) {
      if (mounted) setState(() => _error = friendlyError(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  String get _grouped => (_secret ?? '').replaceAllMapped(RegExp(r'.{4}'), (m) => '${m[0]} ').trim();

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final codes = _recovery;
    if (codes != null) {
      return AlertDialog(
        title: const Text('Save your recovery codes'),
        content: SizedBox(
          width: 420,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text('Two-step sign-in is on. If you lose your phone, each of these codes signs you in once. They are shown only now, so write them down or print them.',
                  style: TextStyle(color: c.textSecondary)),
              const SizedBox(height: 14),
              SelectableText(codes.join('\n'), style: const TextStyle(fontFamily: 'monospace', fontSize: 16, height: 1.6)),
            ],
          ),
        ),
        actions: [
          TextButton(onPressed: () => Clipboard.setData(ClipboardData(text: codes.join('\n'))), child: const Text('Copy')),
          FilledButton(onPressed: () => Navigator.pop(context, true), child: const Text('I saved them')),
        ],
      );
    }
    return AlertDialog(
      title: const Text('Turn on two-step sign-in'),
      content: SizedBox(
        width: 420,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('1. Install an authenticator app (Google Authenticator, Microsoft Authenticator or similar).\n2. Add an account and choose "Enter a setup key". Account name: DEMPO. Type of key: time-based.\n3. Type this key, then type the 6-digit code the app shows.',
                style: TextStyle(color: c.textSecondary, height: 1.4)),
            const SizedBox(height: 14),
            if (_secret == null && _error == null) const Center(child: CircularProgressIndicator(strokeWidth: 2)),
            if (_secret != null)
              Row(
                children: [
                  Expanded(child: SelectableText(_grouped, style: const TextStyle(fontFamily: 'monospace', fontSize: 17, fontWeight: FontWeight.w700))),
                  IconButton(tooltip: 'Copy key', icon: const Icon(Icons.copy, size: 18), onPressed: () => Clipboard.setData(ClipboardData(text: _secret!))),
                ],
              ),
            if (_secret != null) ...[
              const SizedBox(height: 12),
              TextField(
                controller: _code,
                keyboardType: TextInputType.number,
                onSubmitted: (_) => _busy ? null : _enable(),
                decoration: const InputDecoration(labelText: '6-digit code', prefixIcon: Icon(Icons.pin_outlined)),
              ),
            ],
            if (_error != null) ...[
              const SizedBox(height: 10),
              Text(_error!, style: const TextStyle(color: AppColors.danger)),
            ],
          ],
        ),
      ),
      actions: [
        TextButton(onPressed: _busy ? null : () => Navigator.pop(context, false), child: const Text('Cancel')),
        FilledButton(onPressed: _busy || _secret == null ? null : _enable, child: const Text('Turn on')),
      ],
    );
  }
}

class _TurnOffDialog extends ConsumerStatefulWidget {
  const _TurnOffDialog();

  @override
  ConsumerState<_TurnOffDialog> createState() => _TurnOffDialogState();
}

class _TurnOffDialogState extends ConsumerState<_TurnOffDialog> {
  final _password = TextEditingController();
  final _code = TextEditingController();
  String? _error;
  bool _busy = false;

  @override
  void dispose() {
    _password.dispose();
    _code.dispose();
    super.dispose();
  }

  Future<void> _off() async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await ref.read(accountApiProvider).mfaDisable(_password.text, _code.text);
      if (mounted) Navigator.pop(context, true);
    } catch (e) {
      if (mounted) setState(() => _error = friendlyError(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('Turn off two-step sign-in'),
      content: SizedBox(
        width: 380,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextField(controller: _password, obscureText: true, decoration: const InputDecoration(labelText: 'Your password')),
            const SizedBox(height: 12),
            TextField(controller: _code, decoration: const InputDecoration(labelText: '6-digit code or a recovery code')),
            if (_error != null) ...[
              const SizedBox(height: 10),
              Text(_error!, style: const TextStyle(color: AppColors.danger)),
            ],
          ],
        ),
      ),
      actions: [
        TextButton(onPressed: _busy ? null : () => Navigator.pop(context, false), child: const Text('Cancel')),
        FilledButton(onPressed: _busy ? null : _off, child: const Text('Turn off')),
      ],
    );
  }
}
