import '../../core/api_client.dart';
import '../../core/models.dart';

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
}
