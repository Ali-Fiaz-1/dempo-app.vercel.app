import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/models.dart';
import '../../core/providers.dart';

final employeesApiProvider = Provider<EmployeesApi>((ref) => EmployeesApi(ref.watch(apiClientProvider)));

class EmployeeQuery {
  const EmployeeQuery({this.search, this.branchId, this.departmentId, this.status, this.page = 1, this.pageSize = 10});

  final String? search;
  final String? branchId;
  final String? departmentId;
  final String? status;
  final int page;
  final int pageSize;

  Map<String, dynamic> toParams() => {
        'search': search,
        'branch_id': branchId,
        'department_id': departmentId,
        'status': status,
        'page': page,
        'page_size': pageSize,
      };
}

class EmployeesApi {
  EmployeesApi(this._api);

  final ApiClient _api;

  Future<PageResult<Employee>> list(EmployeeQuery query) async {
    final data = await _api.get('/employees', query: query.toParams()) as Map<String, dynamic>;
    return PageResult(
      items: (data['items'] as List).map((e) => Employee.fromJson(e as Map<String, dynamic>)).toList(),
      total: data['total'] as int,
      page: data['page'] as int,
      pageSize: data['page_size'] as int,
    );
  }

  Future<Employee> get(String id) async => Employee.fromJson(await _api.get('/employees/$id') as Map<String, dynamic>);

  Future<Employee> create(Map<String, dynamic> body) async =>
      Employee.fromJson(await _api.post('/employees', data: body) as Map<String, dynamic>);

  Future<Employee> update(String id, Map<String, dynamic> body) async =>
      Employee.fromJson(await _api.patch('/employees/$id', data: body) as Map<String, dynamic>);

  Future<Employee> setPhoto(String id, String dataUrl) async =>
      Employee.fromJson(await _api.put('/employees/$id/photo', data: {'image': dataUrl}) as Map<String, dynamic>);

  Future<Employee> removePhoto(String id) async => Employee.fromJson(await _api.delete('/employees/$id/photo') as Map<String, dynamic>);

  Future<List<EmployeeDocument>> documents(String id) async =>
      ((await _api.get('/employees/$id/documents')) as List).map((e) => EmployeeDocument.fromJson(e as Map<String, dynamic>)).toList();

  Future<void> uploadDocument(String id, String fileName, List<int> bytes, String title) =>
      _api.upload('/employees/$id/documents', fileName: fileName, bytes: bytes, fields: {'title': title});

  Future<List<int>> exportData(String id) => _api.download('/employees/$id/data-export');

  Future<void> erase(String id, String code) => _api.post('/employees/$id/erase', data: {'confirm_code': code});

  Future<List<int>> downloadDocument(String id, String documentId) => _api.download('/employees/$id/documents/$documentId/download');

  Future<void> deleteDocument(String id, String documentId) => _api.delete('/employees/$id/documents/$documentId');

  Future<List<NamedRef>> shifts(String branchId) async =>
      ((await _api.get('/shifts', query: {'branch_id': branchId})) as List).map((e) => NamedRef.maybe(e)!).toList();

  Future<ImportResult> importFile(String fileName, List<int> bytes, {required bool dryRun, bool invite = false}) async {
    final d = await _api.upload('/employees/import', fileName: fileName, bytes: bytes, query: {'dry_run': dryRun, 'invite': invite}) as Map<String, dynamic>;
    return ImportResult.fromJson(d);
  }

  Future<List<int>> importTemplate() => _api.download('/employees/import/template');
}

class EmployeeDocument {
  EmployeeDocument.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        title = j['title'] as String,
        filename = j['filename'] as String,
        sizeBytes = j['size_bytes'] as int,
        uploadedBy = (j['uploaded_by'] as Map?)?['full_name'] as String?,
        createdAt = DateTime.tryParse(j['created_at'] as String? ?? '');

  final String id;
  final String title;
  final String filename;
  final int sizeBytes;
  final String? uploadedBy;
  final DateTime? createdAt;
}

class ImportRowResult {
  ImportRowResult.fromJson(Map<String, dynamic> j)
      : row = j['row'] as int,
        name = j['full_name'] as String?,
        email = j['email'] as String?,
        branch = j['branch'] as String?,
        ok = j['status'] == 'new',
        errors = (j['errors'] as List).cast<String>();

  final int row;
  final String? name;
  final String? email;
  final String? branch;
  final bool ok;
  final List<String> errors;
}

class ImportResult {
  ImportResult.fromJson(Map<String, dynamic> j)
      : total = j['total'] as int,
        valid = j['valid'] as int,
        errors = j['errors'] as int,
        created = j['created'] as int,
        invited = j['invited'] as int,
        rows = (j['rows'] as List).map((e) => ImportRowResult.fromJson(e as Map<String, dynamic>)).toList();

  final int total;
  final int valid;
  final int errors;
  final int created;
  final int invited;
  final List<ImportRowResult> rows;
}
