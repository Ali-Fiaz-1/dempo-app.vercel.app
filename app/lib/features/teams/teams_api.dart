import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/providers.dart';

final teamsApiProvider = Provider<TeamsApi>((ref) => TeamsApi(ref.watch(apiClientProvider)));

class TeamMemberRef {
  TeamMemberRef.fromJson(Map<String, dynamic> j)
      : employeeId = j['employee_id'] as String,
        fullName = j['full_name'] as String,
        position = j['position'] as String?;

  final String employeeId;
  final String fullName;
  final String? position;
}

class Team {
  Team.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        name = j['name'] as String,
        description = j['description'] as String?,
        branchId = j['branch_id'] as String,
        branchName = j['branch_name'] as String,
        leadId = (j['lead'] as Map?)?['id'] as String?,
        leadName = (j['lead'] as Map?)?['full_name'] as String?,
        isActive = j['is_active'] as bool,
        members = (j['members'] as List).map((e) => TeamMemberRef.fromJson(e as Map<String, dynamic>)).toList();

  final String id;
  final String name;
  final String? description;
  final String branchId;
  final String branchName;
  final String? leadId;
  final String? leadName;
  final bool isActive;
  final List<TeamMemberRef> members;
}

class LeadChoice {
  LeadChoice.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        fullName = j['full_name'] as String,
        roleName = j['role_name'] as String;

  final String id;
  final String fullName;
  final String roleName;
}

class TeamsApi {
  TeamsApi(this._api);

  final ApiClient _api;

  Future<List<Team>> list({bool includeInactive = false}) async {
    final d = await _api.get('/teams', query: {'include_inactive': includeInactive}) as List;
    return d.map((e) => Team.fromJson(e as Map<String, dynamic>)).toList();
  }

  Future<List<LeadChoice>> leadChoices(String branchId) async {
    final d = await _api.get('/teams/lead-choices', query: {'branch_id': branchId}) as List;
    return d.map((e) => LeadChoice.fromJson(e as Map<String, dynamic>)).toList();
  }

  Future<void> create(Map<String, dynamic> body) => _api.post('/teams', data: body);

  Future<void> update(String id, Map<String, dynamic> body) => _api.patch('/teams/$id', data: body);
}
