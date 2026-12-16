import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/providers.dart';

/// An AI threshold profile (POST-04): the posture and movement limits for one kind of work.
class ThresholdProfile {
  ThresholdProfile.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        name = j['name'] as String,
        description = j['description'] as String?,
        isDefault = j['is_default'] as bool,
        neck = (j['max_neck_deg'] as num).toDouble(),
        torso = (j['max_torso_lean_deg'] as num).toDouble(),
        tilt = (j['max_shoulder_tilt_deg'] as num).toDouble(),
        movement = (j['movement_limit'] as num).toDouble(),
        idleAfter = j['idle_after_minutes'] as int,
        inactiveAfter = j['inactive_after_minutes'] as int,
        positions = (j['positions'] as List).cast<String>(),
        departmentIds = (j['department_ids'] as List).cast<String>(),
        employeeCount = j['employee_count'] as int;

  final String id;
  final String name;
  final String? description;
  final bool isDefault;
  final double neck;
  final double torso;
  final double tilt;
  final double movement;
  final int idleAfter;
  final int inactiveAfter;
  final List<String> positions;
  final List<String> departmentIds;
  final int employeeCount;
}

class ProfileDepartment {
  ProfileDepartment.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        name = j['name'] as String,
        branchName = j['branch_name'] as String? ?? '';

  final String id;
  final String name;
  final String branchName;

  String get label => branchName.isEmpty ? name : '$name · $branchName';
}

class ProfileOptions {
  ProfileOptions.fromJson(Map<String, dynamic> j)
      : positions = (j['positions'] as List).cast<String>(),
        departments = (j['departments'] as List).map((e) => ProfileDepartment.fromJson(e as Map<String, dynamic>)).toList();

  final List<String> positions;
  final List<ProfileDepartment> departments;
}

class ProfilesApi {
  ProfilesApi(this._api);

  final ApiClient _api;

  Future<List<ThresholdProfile>> list() async =>
      (await _api.get('/threshold-profiles') as List).map((e) => ThresholdProfile.fromJson(e as Map<String, dynamic>)).toList();

  Future<ProfileOptions> options() async =>
      ProfileOptions.fromJson(await _api.get('/threshold-profiles/options') as Map<String, dynamic>);

  Future<void> create(Map<String, dynamic> body) => _api.post('/threshold-profiles', data: body);

  Future<void> update(String id, Map<String, dynamic> body) => _api.patch('/threshold-profiles/$id', data: body);

  Future<void> delete(String id) => _api.delete('/threshold-profiles/$id');
}

final profilesApiProvider = Provider<ProfilesApi>((ref) => ProfilesApi(ref.watch(apiClientProvider)));
