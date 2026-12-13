import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/models.dart';
import '../../core/providers.dart';

final branchesApiProvider = Provider<BranchesApi>((ref) => BranchesApi(ref.watch(apiClientProvider)));

class BranchesApi {
  BranchesApi(this._api);

  final ApiClient _api;

  Future<List<Branch>> list({String? search, String? status}) async {
    final data = await _api.get('/branches', query: {'search': search, 'status': status}) as List;
    return data.map((e) => Branch.fromJson(e as Map<String, dynamic>)).toList();
  }

  Future<Branch> create(Map<String, dynamic> body) async =>
      Branch.fromJson(await _api.post('/branches', data: body) as Map<String, dynamic>);

  Future<Branch> update(String id, Map<String, dynamic> body) async =>
      Branch.fromJson(await _api.patch('/branches/$id', data: body) as Map<String, dynamic>);

  Future<Branch> setActive(String id, bool active) async =>
      Branch.fromJson(await _api.post('/branches/$id/${active ? 'activate' : 'deactivate'}') as Map<String, dynamic>);

  Future<List<Department>> departments({String? branchId}) async {
    final data = await _api.get('/departments', query: {'branch_id': branchId}) as List;
    return data.map((e) => Department.fromJson(e as Map<String, dynamic>)).toList();
  }
}
