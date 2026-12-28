import 'dart:async';

import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/models.dart';
import '../../core/permissions.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import '../auth/auth_controller.dart';
import '../account/account_api.dart' show passwordProblem;
import '../branches/branches_api.dart';
import '../notifications/notifications_api.dart' show timeAgo;
import 'roles_tab.dart';
import 'users_api.dart';

/// Users & roles (AUTH-01, AUTH-08, AUTH-10): accounts on one tab, role permissions on the other.
class UsersScreen extends ConsumerWidget {
  const UsersScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final isAdmin = ref.watch(currentUserProvider).can(Perm.usersManage);
    return DefaultTabController(
      length: isAdmin ? 2 : 1,
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const PageHeader(title: 'Accounts & access', subtitle: 'Who can sign in, and what each role may do'),
            const SizedBox(height: 12),
            if (isAdmin)
              const TabBar(
                isScrollable: true,
                tabAlignment: TabAlignment.start,
                tabs: [Tab(text: 'Accounts'), Tab(text: 'Roles & what they can do')],
              ),
            const SizedBox(height: 12),
            Expanded(child: isAdmin ? const TabBarView(children: [_AccountsTab(), RolesTab()]) : const _AccountsTab()),
          ],
        ),
      ),
    );
  }
}

final _rolesProvider = FutureProvider.autoDispose<List<RoleDetail>>((ref) => ref.watch(usersApiProvider).roles());
final _branchesProvider = FutureProvider.autoDispose<List<Branch>>((ref) => ref.watch(branchesApiProvider).list());

class _AccountsTab extends ConsumerStatefulWidget {
  const _AccountsTab();

  @override
  ConsumerState<_AccountsTab> createState() => _AccountsTabState();
}

class _AccountsTabState extends ConsumerState<_AccountsTab> {
  PageResult<UserAccount>? _result;
  String? _error;
  String _search = '';
  String? _role;
  bool? _active;
  int _page = 1;
  Timer? _debounce;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _debounce?.cancel();
    super.dispose();
  }

  Future<void> _load() async {
    try {
      final r = await ref.read(usersApiProvider).list(search: _search, roleKey: _role, active: _active, page: _page);
      if (!mounted) return;
      setState(() {
        _result = r;
        _error = null;
      });
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    }
  }

  void _filter(VoidCallback change) {
    setState(() {
      change();
      _page = 1;
    });
    _load();
  }

  void _goto(int page) {
    setState(() => _page = page);
    _load();
  }

  Future<void> _toggle(UserAccount u) async {
    try {
      await ref.read(usersApiProvider).setActive(u.id, !u.isActive);
      if (mounted) {
        AppToast.show(context, u.isActive ? '${u.fullName} was deactivated and signed out.' : '${u.fullName} can sign in again.', kind: ToastKind.success);
      }
      _load();
    } on ApiException catch (e) {
      if (mounted) AppToast.show(context, e.message, kind: ToastKind.error);
    }
  }

  Future<void> _resend(UserAccount u, {bool newPassword = false}) async {
    try {
      final r = await ref.read(usersApiProvider).resendSetup(u.id, newTemporaryPassword: newPassword);
      if (!mounted) return;
      if (r.temporaryPassword != null) {
        await showCredentials(context, email: u.email, temporaryPassword: r.temporaryPassword!, emailSent: r.emailSent);
      } else {
        AppToast.show(context, u.activationPending ? 'A new activation link was sent to ${u.email}.' : 'A new set-password link was sent to ${u.email}.', kind: ToastKind.success);
      }
    } on ApiException catch (e) {
      if (mounted) AppToast.show(context, e.message, kind: ToastKind.error);
    }
  }

  Future<void> _resetMfa(UserAccount u) async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Turn off two-step sign-in?'),
        content: Text('${u.fullName} will be signed out everywhere and can sign in with the password alone until they turn it on again. Use this when their phone is lost.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Turn off')),
        ],
      ),
    );
    if (ok != true) return;
    try {
      await ref.read(usersApiProvider).resetMfa(u.id);
      if (mounted) AppToast.show(context, 'Two-step sign-in is off for ${u.fullName}.', kind: ToastKind.success);
      _load();
    } on ApiException catch (e) {
      if (mounted) AppToast.show(context, e.message, kind: ToastKind.error);
    }
  }

  Future<void> _form([UserAccount? u]) async {
    final saved = await showDialog<bool>(context: context, builder: (_) => UserFormDialog(user: u));
    if (saved == true) _load();
  }

  Widget _row(UserAccount u, String myId) {
    final c = context.colors;
    final self = u.id == myId;
    final last = u.activationPending ? 'Waiting for activation' : !u.hasPassword ? 'Waiting to set a password' : (u.lastLoginAt == null ? 'Never signed in' : 'Last sign-in ${timeAgo(u.lastLoginAt!)}');
    return HoverCard(
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
        child: Row(
          children: [
            AppAvatar(name: u.fullName, size: 40),
            const SizedBox(width: 14),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('${u.fullName}${self ? '  (you)' : ''}', style: const TextStyle(fontWeight: FontWeight.w600)),
                  Text(u.email, style: TextStyle(color: c.textSecondary, fontSize: 13)),
                  Text(last, style: TextStyle(color: c.textMuted, fontSize: 12)),
                ],
              ),
            ),
            Wrap(
              spacing: 8,
              children: [
                AppBadge(u.roleName, color: AppColors.primary, dot: false),
                if (u.branch != null) AppBadge(u.branch!.name, color: AppColors.info, dot: false),
                StatusChip(u.isActive ? 'active' : 'inactive'),
                if (u.mfaEnabled) const AppBadge('2-step', color: AppColors.accent, dot: false),
              ],
            ),
            PopupMenuButton<String>(
              tooltip: 'Actions',
              onSelected: (v) {
                if (v == 'edit') _form(u);
                if (v == 'toggle') _toggle(u);
                if (v == 'resend') _resend(u);
                if (v == 'resend_new') _resend(u, newPassword: true);
                if (v == 'mfa') _resetMfa(u);
              },
              itemBuilder: (_) => [
                const PopupMenuItem(value: 'edit', child: Text('Edit')),
                if (u.activationPending) ...const [
                  PopupMenuItem(value: 'resend', child: Text('Resend activation link')),
                  PopupMenuItem(value: 'resend_new', child: Text('New temporary password + link')),
                ] else if (!u.hasPassword)
                  const PopupMenuItem(value: 'resend', child: Text('Resend set-password email')),
                if (!self && u.mfaEnabled && ref.read(currentUserProvider).can(Perm.usersManage)) const PopupMenuItem(value: 'mfa', child: Text('Turn off two-step sign-in')),
                if (!self) PopupMenuItem(value: 'toggle', child: Text(u.isActive ? 'Deactivate' : 'Reactivate')),
              ],
            ),
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final me = ref.watch(currentUserProvider);
    final c = context.colors;
    final canCreate = me.canAny([Perm.usersManage, Perm.usersCreateEmployee]);
    final roles = ref.watch(_rolesProvider).value ?? const <RoleDetail>[];
    final result = _result;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Wrap(
          spacing: 12,
          runSpacing: 12,
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            SizedBox(
              width: 280,
              child: TextField(
                decoration: const InputDecoration(hintText: 'Search name or email', prefixIcon: Icon(Icons.search), isDense: true),
                onChanged: (v) {
                  _debounce?.cancel();
                  _debounce = Timer(const Duration(milliseconds: 300), () => _filter(() => _search = v.trim()));
                },
              ),
            ),
            SizedBox(
              width: 190,
              child: DropdownButtonFormField<String?>(
                initialValue: _role,
                isDense: true,
                decoration: const InputDecoration(labelText: 'Role'),
                items: [
                  const DropdownMenuItem(value: null, child: Text('All roles')),
                  for (final r in roles) DropdownMenuItem(value: r.key, child: Text(r.name)),
                ],
                onChanged: (v) => _filter(() => _role = v),
              ),
            ),
            SizedBox(
              width: 160,
              child: DropdownButtonFormField<bool?>(
                initialValue: _active,
                isDense: true,
                decoration: const InputDecoration(labelText: 'Status'),
                items: const [
                  DropdownMenuItem(value: null, child: Text('All')),
                  DropdownMenuItem(value: true, child: Text('Active')),
                  DropdownMenuItem(value: false, child: Text('Deactivated')),
                ],
                onChanged: (v) => _filter(() => _active = v),
              ),
            ),
            if (canCreate)
              FilledButton.icon(onPressed: _form, icon: const Icon(Icons.person_add_alt_1_outlined, size: 18), label: const Text('Add account')),
          ],
        ),
        const SizedBox(height: 16),
        Expanded(
          child: _error != null
              ? ErrorView(message: _error!, onRetry: _load)
              : result == null
                  ? const SkeletonList()
                  : result.items.isEmpty
                      ? const EmptyState(title: 'No accounts match', message: 'Try a different search or filter.', icon: Icons.person_search_outlined)
                      : Column(
                          children: [
                            Expanded(
                              child: ListView.separated(
                                itemCount: result.items.length,
                                separatorBuilder: (_, _) => const SizedBox(height: 8),
                                itemBuilder: (_, i) => _row(result.items[i], me.id),
                              ),
                            ),
                            Row(
                              mainAxisAlignment: MainAxisAlignment.end,
                              children: [
                                Text('${result.firstIndex}–${result.lastIndex} of ${result.total}', style: TextStyle(color: c.textSecondary)),
                                IconButton(onPressed: result.hasPrevious ? () => _goto(_page - 1) : null, icon: const Icon(Icons.chevron_left)),
                                IconButton(onPressed: result.hasNext ? () => _goto(_page + 1) : null, icon: const Icon(Icons.chevron_right)),
                              ],
                            ),
                          ],
                        ),
        ),
      ],
    );
  }
}

/// Add or edit an account. Super Admin picks any role; HR may only add Employee accounts (AUTH-01).
class UserFormDialog extends ConsumerStatefulWidget {
  const UserFormDialog({super.key, this.user});

  final UserAccount? user;

  @override
  ConsumerState<UserFormDialog> createState() => _UserFormDialogState();
}

class _UserFormDialogState extends ConsumerState<UserFormDialog> {
  final _formKey = GlobalKey<FormState>();
  late final _name = TextEditingController(text: widget.user?.fullName);
  late final _email = TextEditingController(text: widget.user?.email);
  late final _phone = TextEditingController(text: widget.user?.phone);
  final _initial = TextEditingController();
  late String _role = widget.user?.roleKey ?? 'employee';
  late String? _branch = widget.user?.branch?.id;
  bool _saving = false;
  String? _error;

  @override
  void dispose() {
    _name.dispose();
    _email.dispose();
    _phone.dispose();
    _initial.dispose();
    super.dispose();
  }

  Future<void> _save(bool isAdmin) async {
    if (!_formKey.currentState!.validate()) return;
    setState(() {
      _saving = true;
      _error = null;
    });
    final api = ref.read(usersApiProvider);
    final branch = _role == 'super_admin' ? null : _branch;
    try {
      if (widget.user == null) {
        final made = await api.create(
          email: _email.text.trim(),
          fullName: _name.text.trim(),
          roleKey: _role,
          branchId: branch,
          phone: _phone.text.trim(),
          initialPassword: _initial.text,
        );
        if (mounted) {
          await showCredentials(
            context,
            email: _email.text.trim(),
            temporaryPassword: made.temporaryPassword ?? _initial.text,
            emailSent: made.emailSent,
          );
          if (mounted) Navigator.of(context).pop(true);
        }
      } else {
        await api.update(widget.user!.id, {
          'full_name': _name.text.trim(),
          'email': _email.text.trim(),
          'phone': _phone.text.trim().isEmpty ? null : _phone.text.trim(),
          'branch_id': branch,
          if (isAdmin && _role != widget.user!.roleKey) 'role_key': _role,
        });
        if (mounted) {
          Navigator.of(context).pop(true);
          AppToast.show(context, 'Account saved.', kind: ToastKind.success);
        }
      }
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final isAdmin = ref.watch(currentUserProvider).can(Perm.usersManage);
    final roles = ref.watch(_rolesProvider).value ?? const <RoleDetail>[];
    final branches = (ref.watch(_branchesProvider).value ?? const <Branch>[]).where((b) => b.status == 'active' || b.id == _branch).toList();
    final choices = isAdmin ? roles : roles.where((r) => r.key == 'employee').toList();
    return AlertDialog(
      title: Text(widget.user == null ? 'Add account' : 'Edit account'),
      content: SizedBox(
        width: 460,
        child: Form(
          key: _formKey,
          child: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                if (_error != null)
                  Container(
                    width: double.infinity,
                    margin: const EdgeInsets.only(bottom: 14),
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(color: AppColors.danger.withValues(alpha: 0.10), borderRadius: BorderRadius.circular(AppRadius.md)),
                    child: Text(_error!, style: const TextStyle(color: AppColors.danger)),
                  ),
                TextFormField(
                  controller: _name,
                  decoration: const InputDecoration(labelText: 'Full name'),
                  validator: (v) => (v ?? '').trim().length < 2 ? 'Enter a name.' : null,
                ),
                const SizedBox(height: 14),
                TextFormField(
                  controller: _email,
                  keyboardType: TextInputType.emailAddress,
                  decoration: const InputDecoration(labelText: 'Work email'),
                  validator: (v) => RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$').hasMatch((v ?? '').trim()) ? null : 'Enter a valid email.',
                ),
                const SizedBox(height: 14),
                TextFormField(controller: _phone, keyboardType: TextInputType.phone, decoration: const InputDecoration(labelText: 'Mobile number (optional)')),
                const SizedBox(height: 14),
                DropdownButtonFormField<String>(
                  initialValue: choices.any((r) => r.key == _role) ? _role : null,
                  decoration: const InputDecoration(labelText: 'Role'),
                  items: [for (final r in choices) DropdownMenuItem(value: r.key, child: Text(r.name))],
                  onChanged: (v) => setState(() => _role = v ?? _role),
                ),
                if (_role != 'super_admin') ...[
                  const SizedBox(height: 14),
                  DropdownButtonFormField<String>(
                    initialValue: branches.any((b) => b.id == _branch) ? _branch : null,
                    decoration: const InputDecoration(labelText: 'Branch'),
                    items: [for (final b in branches) DropdownMenuItem(value: b.id, child: Text(b.name))],
                    onChanged: (v) => setState(() => _branch = v),
                    validator: (v) => v == null ? 'Choose a branch.' : null,
                  ),
                ],
                if (widget.user == null) ...[
                  const SizedBox(height: 14),
                  TextFormField(
                    controller: _initial,
                    decoration: const InputDecoration(labelText: 'Temporary password (optional)', helperText: 'Leave empty and DEMPO makes one for you.'),
                    validator: (v) => (v ?? '').isEmpty ? null : passwordProblem(v!),
                  ),
                  const SizedBox(height: 10),
                  Text(
                    'We email an activation link (24 hours, works once, only for this e-mail address). You give the person the temporary password yourself. '
                    'They choose their own password and connect Google Authenticator.',
                    style: TextStyle(color: context.colors.textMuted, fontSize: 12),
                  ),
                ],
              ],
            ),
          ),
        ),
      ),
      actions: [
        TextButton(onPressed: _saving ? null : () => Navigator.of(context).pop(false), child: const Text('Cancel')),
        FilledButton(onPressed: _saving ? null : () => _save(isAdmin), child: Text(widget.user == null ? 'Create & invite' : 'Save')),
      ],
    );
  }
}


/// Shown once after an account is created (or a new temporary password is made): the administrator hands this over in person.
Future<void> showCredentials(BuildContext context, {required String email, required String temporaryPassword, required bool emailSent}) {
  return showDialog<void>(
    context: context,
    barrierDismissible: false,
    builder: (ctx) {
      final c = ctx.colors;
      Widget row(String label, String value) => Container(
            margin: const EdgeInsets.only(bottom: 10),
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
            decoration: BoxDecoration(color: c.surfaceHigh, borderRadius: BorderRadius.circular(AppRadius.md), border: Border.all(color: c.border)),
            child: Row(
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(label, style: TextStyle(color: c.textMuted, fontSize: 12)),
                      SelectableText(value, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 16)),
                    ],
                  ),
                ),
                IconButton(tooltip: 'Copy', icon: const Icon(Icons.copy, size: 18), onPressed: () => Clipboard.setData(ClipboardData(text: value))),
              ],
            ),
          );
      return AlertDialog(
        title: const Text('Account created'),
        content: SizedBox(
          width: 440,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                emailSent
                    ? 'The activation link was e-mailed. It works for 24 hours, once, and only for this address.'
                    : 'The e-mail could not be sent (e-mail is not set up on the server). Use Resend activation link once it is.',
                style: TextStyle(color: emailSent ? c.textSecondary : AppColors.warning),
              ),
              const SizedBox(height: 14),
              row('User name (e-mail)', email),
              row('Temporary password', temporaryPassword),
              Text(
                'Give these two to the person yourself. The password is shown only now and is not in the e-mail. '
                'They open the link, choose their own password and connect Google Authenticator.',
                style: TextStyle(color: c.textMuted, fontSize: 12),
              ),
            ],
          ),
        ),
        actions: [FilledButton(onPressed: () => Navigator.pop(ctx), child: const Text('Done'))],
      );
    },
  );
}
