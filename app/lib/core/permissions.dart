/// Permission keys, matching backend/app/core/permissions.py.
class Perm {
  static const branchesManage = 'branches.manage';
  static const branchesView = 'branches.view';
  static const employeesManage = 'employees.manage';
  static const employeesView = 'employees.view';
  static const auditView = 'audit.view';
  static const settingsManage = 'settings.manage';

  static const anyBranches = [branchesView, branchesManage];
  static const anyEmployees = [employeesView, employeesManage];
}
