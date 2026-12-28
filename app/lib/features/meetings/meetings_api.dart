import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/providers.dart';

final meetingsApiProvider = Provider<MeetingsApi>((ref) => MeetingsApi(ref.watch(apiClientProvider)));

class Invitee {
  Invitee.fromJson(Map<String, dynamic> j)
      : userId = j['user_id'] as String,
        name = j['full_name'] as String,
        response = j['response'] as String;

  final String userId;
  final String name;
  final String response;
}

class Meeting {
  Meeting.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        title = j['title'] as String,
        agenda = j['agenda'] as String?,
        kind = j['kind'] as String,
        startsAt = DateTime.parse(j['starts_at'] as String).toLocal(),
        endsAt = DateTime.parse(j['ends_at'] as String).toLocal(),
        durationMinutes = j['duration_minutes'] as int,
        link = j['link'] as String?,
        status = j['status'] as String,
        organizerName = j['organizer_name'] as String,
        teamName = j['team_name'] as String?,
        departmentName = j['department_name'] as String?,
        invitees = (j['invitees'] as List).map((e) => Invitee.fromJson(e as Map<String, dynamic>)).toList(),
        myResponse = j['my_response'] as String?,
        canEdit = j['can_edit'] as bool,
        counts = (j['counts'] as Map).map((k, v) => MapEntry(k as String, v as int));

  final String id;
  final String title;
  final String? agenda;
  final String kind;
  final DateTime startsAt;
  final DateTime endsAt;
  final int durationMinutes;
  final String? link;
  final String status;
  final String organizerName;
  final String? teamName;
  final String? departmentName;
  final List<Invitee> invitees;
  final String? myResponse; // null: I am the organizer
  final bool canEdit;
  final Map<String, int> counts;

  bool get cancelled => status == 'cancelled';

  String get kindText => switch (kind) {
        'department' => 'Department${departmentName == null ? '' : ': $departmentName'}',
        'team' => 'Team${teamName == null ? '' : ': $teamName'}',
        'one_to_one' => 'One-to-one',
        _ => 'Group',
      };
}

class PersonChoice {
  PersonChoice.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        name = j['full_name'] as String,
        role = j['role_name'] as String,
        branch = j['branch_name'] as String?;

  final String id;
  final String name;
  final String role;
  final String? branch;
}

class MeetingsApi {
  MeetingsApi(this._api);

  final ApiClient _api;

  Future<List<Meeting>> list(String when) async =>
      ((await _api.get('/meetings', query: {'when': when})) as List).map((e) => Meeting.fromJson(e as Map<String, dynamic>)).toList();

  Future<List<PersonChoice>> people({String? q}) async =>
      ((await _api.get('/meetings/people', query: {'q': q})) as List).map((e) => PersonChoice.fromJson(e as Map<String, dynamic>)).toList();

  Future<void> create(Map<String, dynamic> body) => _api.post('/meetings', data: body);

  Future<void> update(String id, Map<String, dynamic> body) => _api.patch('/meetings/$id', data: body);

  Future<void> respond(String id, String response) => _api.post('/meetings/$id/respond', data: {'response': response});
}
