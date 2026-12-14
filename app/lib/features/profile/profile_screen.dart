import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/theme.dart';
import '../../shared/widgets.dart';
import '../auth/auth_controller.dart';

/// The signed-in user's profile. Editing name, phone, photo and password (AUTH-06) comes in Phase 2.
class ProfileScreen extends ConsumerWidget {
  const ProfileScreen({super.key});

  static const _scopeLabels = {
    'all': 'All branches',
    'branch': 'Own branch only',
    'self': 'Own records only',
  };

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final me = ref.watch(currentUserProvider);
    final text = Theme.of(context).textTheme;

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
                    Text(me.fullName, style: text.headlineSmall?.copyWith(fontWeight: FontWeight.w700)),
                    const SizedBox(height: 4),
                    Text(me.email, style: TextStyle(color: context.colors.textSecondary)),
                    const SizedBox(height: 10),
                    Wrap(
                      spacing: 8,
                      children: [
                        Chip(label: Text(me.role.name), backgroundColor: AppColors.primary.withValues(alpha: 0.16)),
                        if (me.employeeCode != null) Chip(label: Text(me.employeeCode!)),
                      ],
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
              InfoRow(label: 'Phone', value: me.phone, icon: Icons.phone_outlined),
            ],
          ),
        ),
        const SizedBox(height: 16),
        SectionCard(
          title: 'Permissions',
          child: Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              for (final permission in me.role.permissions.toList()..sort())
                Chip(
                  label: Text(permission, style: const TextStyle(fontSize: 12)),
                  backgroundColor: context.colors.surfaceHigh,
                  side: BorderSide(color: context.colors.border),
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
