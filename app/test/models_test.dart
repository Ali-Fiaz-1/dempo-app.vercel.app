import 'package:dempo_app/core/models.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('Me parses role, permissions and branch', () {
    final me = Me.fromJson({
      'id': '1',
      'email': 'manager.lahore@dempo.test',
      'full_name': 'Usman Tariq',
      'role': {
        'key': 'branch_manager',
        'name': 'Branch Manager',
        'scope': 'branch',
        'permissions': ['branches.view', 'employees.view'],
      },
      'branch': {'id': 'b1', 'name': 'Lahore Head Office', 'city': 'Lahore'},
      'employee_code': 'EMP003',
    });
    expect(me.firstName, 'Usman');
    expect(me.can('branches.view'), isTrue);
    expect(me.can('branches.manage'), isFalse);
    expect(me.canAny(['branches.manage', 'employees.view']), isTrue);
    expect(me.branch!.name, 'Lahore Head Office');
  });

  test('Branch shows off days and short times', () {
    final branch = Branch.fromJson({
      'id': 'b1',
      'name': 'Lahore Head Office',
      'code': 'LHR',
      'city': 'Lahore',
      'status': 'active',
      'work_start': '09:00:00',
      'work_end': '18:00:00',
      'working_days': [0, 1, 2, 3, 4, 5],
      'employee_count': 11,
      'department_count': 4,
      'manager': {'id': 'u1', 'full_name': 'Usman Tariq', 'email': 'manager.lahore@dempo.test'},
    });
    expect(branch.workStart, '09:00');
    expect(branch.offDaysLabel, 'Sun off');
    expect(branch.managerName, 'Usman Tariq');
  });

  test('PageResult range and navigation', () {
    final page = PageResult<int>(items: List.filled(4, 0), total: 24, page: 3, pageSize: 10);
    expect(page.firstIndex, 21);
    expect(page.lastIndex, 24);
    expect(page.hasPrevious, isTrue);
    expect(page.hasNext, isFalse);
  });
}
