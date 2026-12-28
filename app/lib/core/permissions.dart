/// Permission keys, matching backend/app/core/permissions.py.
class Perm {
  static const settingsManage = 'settings.manage';
  static const auditView = 'audit.view';
  static const usersManage = 'users.manage';
  static const usersCreateEmployee = 'users.create_employee';
  static const usersView = 'users.view';
  static const branchesManage = 'branches.manage';
  static const branchesView = 'branches.view';
  static const camerasManage = 'cameras.manage';
  static const camerasView = 'cameras.view';
  static const employeesManage = 'employees.manage';
  static const employeesView = 'employees.view';
  static const attendanceManage = 'attendance.manage';
  static const attendanceApprove = 'attendance.approve';
  static const attendanceSelf = 'attendance.self';
  static const attendanceSettings = 'attendance.settings';
  static const tasksManage = 'tasks.manage';
  static const tasksView = 'tasks.view';
  static const tasksSelf = 'tasks.self';
  static const monitoringView = 'monitoring.view';
  static const monitoringSelf = 'monitoring.self';
  static const scoresView = 'scores.view';
  static const scoresSelf = 'scores.self';
  static const reportsView = 'reports.view';
  static const reportsSelf = 'reports.self';
  static const aiView = 'ai.view';
  static const aiSelf = 'ai.self';
  static const alertsView = 'alerts.view';
  static const alertsSelf = 'alerts.self';
  static const announcementsManage = 'announcements.manage';
  static const announcementsView = 'announcements.view';
  static const teamsManage = 'teams.manage';
  static const teamsView = 'teams.view';

  static const anyBranches = [branchesView, branchesManage];
  static const anyEmployees = [employeesView, employeesManage];
  static const anyUsers = [usersView, usersManage, usersCreateEmployee];
  static const anyAttendance = [attendanceManage, attendanceApprove, attendanceSelf];
  static const anyLeave = [attendanceSelf, attendanceApprove, attendanceManage];
  static const anyTasks = [tasksManage, tasksView, tasksSelf];
  static const anyTeams = [teamsView, teamsManage];
  static const anyAnnouncements = [announcementsView, announcementsManage];
  static const anyCameras = [camerasView, camerasManage];
  static const anyScores = [scoresView, scoresSelf];
  static const anyAlerts = [alertsView, alertsSelf];
  static const anyReports = [reportsView, reportsSelf];
}
