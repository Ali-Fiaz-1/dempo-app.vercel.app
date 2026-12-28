import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/models.dart';
import '../../core/providers.dart';

class UserAccount {
  UserAccount.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        email = j['email'] as String,
        fullName = j['full_name'] as String,
        phone = j['phone'] as String?,
        roleKey = (j['role'] as Map)['key'] as String,
        roleName = (j['role'] as Map)['name'] as String,
        branch = j['branch'] == null ? null : BranchRef.fromJson(j['branch'] as Map<String, dynamic>),
        isActive = j['is_active'] as bool,
        hasPassword = j['has_password'] as bool? ?? false,
        activationPending = j['activation_pending'] as bool? ?? false,
        mfaEnabled = j['mfa_enabled'] as bool? ?? false,
        lastLoginAt = DateTime.tryParse(j['last_login_at'] as String? ?? '');

  final String id;
  final String email;
  final String fullName;
  final String? phone;
  final bool mfaEnabled;
  final String roleKey;
  final String roleName;
  final BranchRef? branch;
  final bool isActive;
  final bool hasPassword;
  final bool activationPending; // created, but the person has not finished the activation link yet
  final DateTime? lastLoginAt;
}

/// What came back when an account was created or its link was sent again.
class AccountInvite {
  const AccountInvite(this.emailSent, this.temporaryPassword);

  final bool emailSent;
  final String? temporaryPassword; // only when the server made the password: shown once
}

class RoleDetail {
  RoleDetail.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        key = j['key'] as String,
        name = j['name'] as String,
        description = j['description'] as String?,
        scope = j['scope'] as String,
        permissions = (j['permissions'] as List).cast<String>().toSet(),
        isSystem = j['is_system'] as bool,
        userCount = j['user_count'] as int? ?? 0;

  final String id;
  final String key;
  final String name;
  final String? description;
  final String scope;
  final Set<String> permissions;
  final bool isSystem;
  final int userCount;
}

class PermissionGroup {
  PermissionGroup(this.area, this.permissions);
  final String area;
  final List<String> permissions;
}

class UsersApi {
  UsersApi(this._api);

  final ApiClient _api;

  Future<PageResult<UserAccount>> list({String? search, String? roleKey, bool? active, int page = 1}) async {
    final d = await _api.get('/users', query: {
      'search': search,
      'role_key': roleKey,
      'active': active,
      'page': page,
      'page_size': 25,
    }) as Map<String, dynamic>;
    return PageResult(
      items: (d['items'] as List).map((e) => UserAccount.fromJson(e as Map<String, dynamic>)).toList(),
      total: d['total'] as int,
      page: d['page'] as int,
      pageSize: d['page_size'] as int,
    );
  }

  /// Returns whether the activation e-mail could be sent, and the temporary password when the server made one.
  Future<AccountInvite> create({
    required String email,
    required String fullName,
    required String roleKey,
    String? branchId,
    String? phone,
    String? initialPassword,
  }) async {
    final d = await _api.post('/users', data: {
      'email': email,
      'full_name': fullName,
      'role_key': roleKey,
      'branch_id': branchId,
      'phone': (phone ?? '').isEmpty ? null : phone,
      if ((initialPassword ?? '').isNotEmpty) 'initial_password': initialPassword,
    }) as Map<String, dynamic>;
    return AccountInvite(d['email_sent'] as bool? ?? false, d['temporary_password'] as String?);
  }

  Future<void> update(String id, Map<String, dynamic> body) => _api.patch('/users/$id', data: body);

  Future<void> setActive(String id, bool active) => _api.post('/users/$id/${active ? 'activate' : 'deactivate'}');

  Future<AccountInvite> resendSetup(String id, {bool newTemporaryPassword = false}) async {
    final d = await _api.post('/users/$id/resend-setup${newTemporaryPassword ? '?new_temporary_password=true' : ''}') as Map<String, dynamic>;
    return AccountInvite(d['email_sent'] as bool? ?? false, d['temporary_password'] as String?);
  }

  Future<void> resetMfa(String id) => _api.post('/users/$id/mfa/reset');

  Future<List<RoleDetail>> roles() async =>
      ((await _api.get('/roles')) as List).map((e) => RoleDetail.fromJson(e as Map<String, dynamic>)).toList();

  Future<List<PermissionGroup>> permissionGroups() async => ((await _api.get('/roles/permissions')) as List)
      .map((e) => PermissionGroup(e['area'] as String, (e['permissions'] as List).cast<String>()))
      .toList();

  Future<void> updateRole(String id, Map<String, dynamic> body) => _api.patch('/roles/$id', data: body);

  Future<void> createRole(Map<String, dynamic> body) => _api.post('/roles', data: body);

  Future<void> deleteRole(String id) => _api.delete('/roles/$id');
}

final usersApiProvider = Provider<UsersApi>((ref) => UsersApi(ref.watch(apiClientProvider)));
