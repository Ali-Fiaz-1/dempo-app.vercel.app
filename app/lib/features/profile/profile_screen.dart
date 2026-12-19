import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/permissions.dart';
import '../face/face_card.dart';
import '../../core/api_client.dart';
import '../../core/models.dart';
import '../../core/theme.dart';
import '../../shared/photo_picker.dart';
import '../../shared/save_file.dart';
import '../../shared/widgets.dart';
import '../account/account_api.dart';
import '../account/mfa_card.dart';
import '../auth/auth_controller.dart';

/// The signed-in user's profile: edit name and phone, change password, see role and access (AUTH-06).
class ProfileScreen extends ConsumerWidget {
  const ProfileScreen({super.key});

  Future<void> _photo(BuildContext context, WidgetRef ref, {required bool remove}) async {
    try {
      final api = ref.read(accountApiProvider);
      Map<String, dynamic>? json;
      if (remove) {
        json = await api.removePhoto();
      } else {
        final url = await pickPhoto();
        if (url != null) json = await api.setPhoto(url);
      }
      if (json == null) return;
      ref.read(authControllerProvider.notifier).profileChanged(ref.read(currentUserProvider).withAvatar(json['avatar_url'] as String?));
      if (context.mounted) showMessage(context, remove ? 'Photo removed.' : 'Photo saved.');
    } on FormatException catch (e) {
      if (context.mounted) showMessage(context, e.message, error: true);
    } on ApiException catch (e) {
      if (context.mounted) showMessage(context, e.message, error: true);
    }
  }

  static const _scopeLabels = {
    'all': 'All branches',
    'branch': 'Own branch only',
    'self': 'Own records only',
  };

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final me = ref.watch(currentUserProvider);
    final c = context.colors;

    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        const PageHeader(title: 'My profile', subtitle: 'Your account details and access'),
        const SizedBox(height: 20),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(24),
            child: Wrap(
              spacing: 24,
              runSpacing: 16,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                AppAvatar(name: me.fullName, url: me.avatarUrl, size: 88),
                Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(me.fullName, style: context.text.headlineSmall?.copyWith(fontWeight: FontWeight.w700)),
                    const SizedBox(height: 4),
                    Text(me.email, style: TextStyle(color: c.textSecondary)),
                    const SizedBox(height: 10),
                    Wrap(
                      spacing: 8,
                      children: [
                        AppBadge(me.role.name, color: AppColors.primary, dot: false),
                        if (me.employeeCode != null) AppBadge(me.employeeCode!, color: AppColors.info, dot: false),
                      ],
                    ),
                  ],
                ),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    FilledButton.icon(
                      onPressed: () => showDialog<void>(context: context, builder: (_) => _EditProfileDialog(me: me)),
                      icon: const Icon(Icons.edit_outlined, size: 18),
                      label: const Text('Edit details'),
                    ),
                    OutlinedButton.icon(
                      onPressed: () => _photo(context, ref, remove: false),
                      icon: const Icon(Icons.photo_camera_outlined, size: 18),
                      label: Text(me.avatarUrl == null ? 'Add photo' : 'Change photo'),
                    ),
                    if (me.avatarUrl != null) TextButton(onPressed: () => _photo(context, ref, remove: true), child: const Text('Remove photo')),
                    OutlinedButton.icon(
                      onPressed: () => showDialog<void>(context: context, builder: (_) => const _ChangePasswordDialog()),
                      icon: const Icon(Icons.lock_reset_outlined, size: 18),
                      label: const Text('Change password'),
                    ),
                    if (me.employeeId != null)
                      TextButton.icon(
                        onPressed: () async {
                          try {
                            final bytes = await ref.read(accountApiProvider).myData();
                            saveFile('dempo-my-data.json', bytes, mime: 'application/json');
                          } on ApiException catch (e) {
                            if (context.mounted) AppToast.show(context, e.message, kind: ToastKind.error);
                          }
                        },
                        icon: const Icon(Icons.download_outlined, size: 18),
                        label: const Text('Download my data'),
                      ),
                  ],
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 16),
        SectionCard(
          title: 'Account',
          child: Column(
            children: [
              InfoRow(label: 'Role', value: me.role.name, icon: Icons.verified_user_outlined),
              InfoRow(label: 'Access', value: _scopeLabels[me.role.scope], icon: Icons.lock_outline),
              InfoRow(label: 'Branch', value: me.branch?.name, icon: Icons.apartment_outlined),
              InfoRow(label: 'Mobile number', value: me.phone, icon: Icons.phone_outlined),
              InfoRow(
                label: 'Monitoring notice',
                value: me.monitoringAcceptedAt == null ? 'Not accepted yet' : 'Accepted',
                icon: Icons.shield_outlined,
              ),
            ],
          ),
        ),
        if (me.can(Perm.attendanceSelf)) ...[const SizedBox(height: 16), const FaceCard()],
        const SizedBox(height: 16),
        MfaCard(me: me),
        const SizedBox(height: 16),
        SectionCard(
          title: 'What you can do',
          subtitle: '${me.role.permissions.length} permissions from your role',
          child: Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              for (final permission in me.role.permissions.toList()..sort())
                Chip(
                  label: Text(permission, style: const TextStyle(fontSize: 12)),
                  backgroundColor: c.surfaceHigh,
                  visualDensity: VisualDensity.compact,
                ),
            ],
          ),
        ),
        const SizedBox(height: 24),
        Align(
          alignment: Alignment.centerLeft,
          child: OutlinedButton.icon(
            onPressed: () => ref.read(authControllerProvider.notifier).logout(),
            icon: const Icon(Icons.logout),
            label: const Text('Sign out'),
          ),
        ),
      ],
    );
  }
}

class _EditProfileDialog extends ConsumerStatefulWidget {
  const _EditProfileDialog({required this.me});

  final Me me;

  @override
  ConsumerState<_EditProfileDialog> createState() => _EditProfileDialogState();
}

class _EditProfileDialogState extends ConsumerState<_EditProfileDialog> {
  final _formKey = GlobalKey<FormState>();
  late final _name = TextEditingController(text: widget.me.fullName);
  late final _phone = TextEditingController(text: widget.me.phone);
  late final _nick = TextEditingController(text: widget.me.nickname);
  bool _saving = false;
  String? _error;

  @override
  void dispose() {
    _name.dispose();
    _phone.dispose();
    _nick.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    if (!_formKey.currentState!.validate()) return;
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      final json = await ref.read(accountApiProvider).updateProfile(fullName: _name.text.trim(), phone: _phone.text.trim(), nickname: _nick.text.trim());
      final current = ref.read(currentUserProvider);
      ref.read(authControllerProvider.notifier).profileChanged(
        current.withProfile(fullName: json['full_name'] as String, phone: json['phone'] as String?, nickname: json['nickname'] as String?),
      );
      if (mounted) {
        Navigator.of(context).pop();
        AppToast.show(context, 'Your details are saved.', kind: ToastKind.success);
      }
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('Edit your details'),
      content: SizedBox(
        width: 420,
        child: Form(
          key: _formKey,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              if (_error != null) _ErrorBanner(_error!),
              TextFormField(
                controller: _name,
                decoration: const InputDecoration(labelText: 'Full name'),
                validator: (v) => (v ?? '').trim().length < 2 ? 'Enter your name.' : null,
              ),
              const SizedBox(height: 14),
              TextFormField(
                controller: _phone,
                keyboardType: TextInputType.phone,
                decoration: const InputDecoration(labelText: 'Mobile number', hintText: '+92 300 1234567'),
              ),
              const SizedBox(height: 14),
              TextFormField(
                controller: _nick,
                maxLength: 30,
                decoration: const InputDecoration(labelText: 'Nickname (optional)', helperText: 'Shown in the team chat and on game leaderboards.'),
              ),
              const SizedBox(height: 6),
              Text('Your email, role and branch are changed by your administrator.', style: TextStyle(color: context.colors.textMuted, fontSize: 12)),
            ],
          ),
        ),
      ),
      actions: [
        TextButton(onPressed: _saving ? null : () => Navigator.of(context).pop(), child: const Text('Cancel')),
        FilledButton(onPressed: _saving ? null : _save, child: const Text('Save')),
      ],
    );
  }
}

class _ChangePasswordDialog extends ConsumerStatefulWidget {
  const _ChangePasswordDialog();

  @override
  ConsumerState<_ChangePasswordDialog> createState() => _ChangePasswordDialogState();
}

class _ChangePasswordDialogState extends ConsumerState<_ChangePasswordDialog> {
  final _formKey = GlobalKey<FormState>();
  final _current = TextEditingController();
  final _next = TextEditingController();
  final _repeat = TextEditingController();
  bool _saving = false;
  String? _error;

  @override
  void dispose() {
    _current.dispose();
    _next.dispose();
    _repeat.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    if (!_formKey.currentState!.validate()) return;
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await ref.read(accountApiProvider).changePassword(_current.text, _next.text);
      if (mounted) {
        Navigator.of(context).pop();
        AppToast.show(context, 'Password changed. Other devices were signed out.', kind: ToastKind.success);
      }
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('Change password'),
      content: SizedBox(
        width: 420,
        child: Form(
          key: _formKey,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              if (_error != null) _ErrorBanner(_error!),
              TextFormField(
                controller: _current,
                obscureText: true,
                decoration: const InputDecoration(labelText: 'Current password'),
                validator: (v) => (v ?? '').isEmpty ? 'Enter your current password.' : null,
              ),
              const SizedBox(height: 14),
              TextFormField(
                controller: _next,
                obscureText: true,
                decoration: const InputDecoration(labelText: 'New password', helperText: '8+ characters with upper case, lower case and a number'),
                validator: (v) => passwordProblem(v ?? ''),
              ),
              const SizedBox(height: 14),
              TextFormField(
                controller: _repeat,
                obscureText: true,
                decoration: const InputDecoration(labelText: 'Repeat the new password'),
                validator: (v) => v == _next.text ? null : 'The two passwords are not the same.',
              ),
            ],
          ),
        ),
      ),
      actions: [
        TextButton(onPressed: _saving ? null : () => Navigator.of(context).pop(), child: const Text('Cancel')),
        FilledButton(onPressed: _saving ? null : _save, child: const Text('Change password')),
      ],
    );
  }
}

class _ErrorBanner extends StatelessWidget {
  const _ErrorBanner(this.message);

  final String message;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      margin: const EdgeInsets.only(bottom: 14),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: AppColors.danger.withValues(alpha: 0.10),
        borderRadius: BorderRadius.circular(AppRadius.md),
        border: Border.all(color: AppColors.danger.withValues(alpha: 0.4)),
      ),
      child: Text(message, style: const TextStyle(color: AppColors.danger)),
    );
  }
}
