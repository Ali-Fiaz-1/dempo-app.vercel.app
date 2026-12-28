import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/providers.dart';

const badgeNames = <String, String>{
  'great_work': 'Great work',
  'team_player': 'Team player',
  'helpful': 'Helpful',
  'on_time': 'Always on time',
  'customer': 'Happy customer',
};

class Recognition {
  Recognition.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        badge = j['badge'] as String,
        badgeName = j['badge_name'] as String,
        message = j['message'] as String,
        employeeName = j['employee_name'] as String,
        fromName = j['from_name'] as String,
        mine = j['mine'] as bool,
        canDelete = j['can_delete'] as bool,
        createdAt = DateTime.parse(j['created_at'] as String).toLocal();

  final String id;
  final String badge;
  final String badgeName;
  final String message;
  final String employeeName;
  final String fromName;
  final bool mine;
  final bool canDelete;
  final DateTime createdAt;
}

class Recipient {
  Recipient.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        name = j['full_name'] as String,
        branch = j['branch_name'] as String;

  final String id;
  final String name;
  final String branch;
}

class RecognitionApi {
  RecognitionApi(this._api);

  final ApiClient _api;

  Future<List<Recognition>> list({bool mine = false}) async =>
      ((await _api.get('/recognitions', query: {'mine': mine})) as List).map((e) => Recognition.fromJson(e as Map<String, dynamic>)).toList();

  Future<List<Recipient>> people() async =>
      ((await _api.get('/recognitions/people')) as List).map((e) => Recipient.fromJson(e as Map<String, dynamic>)).toList();

  Future<void> give(String employeeId, String badge, String message) =>
      _api.post('/recognitions', data: {'employee_id': employeeId, 'badge': badge, 'message': message});

  Future<void> remove(String id) => _api.delete('/recognitions/$id');
}

final recognitionApiProvider = Provider<RecognitionApi>((ref) => RecognitionApi(ref.watch(apiClientProvider)));
final recognitionWallProvider = FutureProvider.autoDispose<List<Recognition>>((ref) => ref.watch(recognitionApiProvider).list());
final myRecognitionsProvider = FutureProvider.autoDispose<List<Recognition>>((ref) => ref.watch(recognitionApiProvider).list(mine: true));
