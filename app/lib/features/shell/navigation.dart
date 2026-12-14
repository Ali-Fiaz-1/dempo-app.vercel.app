import 'package:material_ui/material_ui.dart';

import '../../core/models.dart';
import '../../core/permissions.dart';

/// One page in the app menu.
class NavItem {
  const NavItem({
    required this.label,
    required this.path,
    required this.icon,
    required this.selectedIcon,
    this.permissions,
    this.keywords = const [],
    this.comingIn,
    this.description,
  });

  final String label;
  final String path;
  final IconData icon;
  final IconData selectedIcon;

  /// The user needs any one of these. Null means everyone.
  final List<String>? permissions;

  /// Extra words for the Ctrl+K search.
  final List<String> keywords;

  /// Roadmap part that builds this page, e.g. "Part 2.7". Null when the page is ready.
  final String? comingIn;

  /// One line shown on the placeholder page and in search.
  final String? description;

  bool get ready => comingIn == null;

  bool visibleFor(Me me) => permissions == null || me.canAny(permissions!);

  bool matches(String query) {
    final q = query.trim().toLowerCase();
    if (q.isEmpty) return true;
    return label.toLowerCase().contains(q) || keywords.any((k) => k.contains(q));
  }
}

class NavSection {
  const NavSection(this.title, this.items);

  final String title;
  final List<NavItem> items;
}

const dashboardItem = NavItem(
  label: 'Dashboard',
  path: '/dashboard',
  icon: Icons.space_dashboard_outlined,
  selectedIcon: Icons.space_dashboard_rounded,
  keywords: ['home', 'overview', 'kpi'],
);

const profileItem = NavItem(
  label: 'My profile',
  path: '/profile',
  icon: Icons.person_outline_rounded,
  selectedIcon: Icons.person_rounded,
  keywords: ['account', 'me', 'password'],
);

const notificationsItem = NavItem(
  label: 'Notifications',
  path: '/notifications',
  icon: Icons.notifications_none_rounded,
  selectedIcon: Icons.notifications_rounded,
  keywords: ['alerts', 'reminders', 'inbox'],
  comingIn: 'Part 2.8',
  description: 'Every alert, reminder and update in one place, with filters and mark as read.',
);

/// The whole menu, grouped. Pages that are not built yet say which part builds them.
const navSections = [
  NavSection('Overview', [
    dashboardItem,
    NavItem(
      label: 'Live board',
      path: '/live',
      icon: Icons.sensors_outlined,
      selectedIcon: Icons.sensors_rounded,
      permissions: [Perm.monitoringView, Perm.attendanceManage],
      keywords: ['who is in', 'status', 'monitoring', 'presence'],
      comingIn: 'Part 3.4',
      description: 'Who is in, on break or away right now, per branch, updated live.',
    ),
  ]),
  NavSection('People', [
    NavItem(
      label: 'Employees',
      path: '/employees',
      icon: Icons.groups_outlined,
      selectedIcon: Icons.groups_rounded,
      permissions: Perm.anyEmployees,
      keywords: ['staff', 'team', 'people', 'documents'],
    ),
    NavItem(
      label: 'Branches',
      path: '/branches',
      icon: Icons.apartment_outlined,
      selectedIcon: Icons.apartment_rounded,
      permissions: Perm.anyBranches,
      keywords: ['offices', 'departments', 'locations'],
    ),
    NavItem(
      label: 'Users & roles',
      path: '/users',
      icon: Icons.admin_panel_settings_outlined,
      selectedIcon: Icons.admin_panel_settings_rounded,
      permissions: Perm.anyUsers,
      keywords: ['accounts', 'permissions', 'invite', 'access'],
      comingIn: 'Part 2.6',
      description: 'Create accounts, invite by email, and choose what each role can do.',
    ),
  ]),
  NavSection('Time', [
    NavItem(
      label: 'Attendance',
      path: '/attendance',
      icon: Icons.fact_check_outlined,
      selectedIcon: Icons.fact_check_rounded,
      permissions: Perm.anyAttendance,
      keywords: ['check in', 'check out', 'timesheet', 'overtime', 'late'],
      comingIn: 'Part 2.7',
      description: 'Check in and out, the attendance calendar, timesheets and overtime.',
    ),
    NavItem(
      label: 'Leave',
      path: '/leave',
      icon: Icons.beach_access_outlined,
      selectedIcon: Icons.beach_access_rounded,
      permissions: Perm.anyLeave,
      keywords: ['holiday', 'time off', 'vacation', 'balance'],
      comingIn: 'Part 2.7',
      description: 'Request leave, see your balance, and approve your team\'s requests.',
    ),
    NavItem(
      label: 'Shifts & holidays',
      path: '/shifts',
      icon: Icons.event_note_outlined,
      selectedIcon: Icons.event_note_rounded,
      permissions: [Perm.attendanceSettings],
      keywords: ['schedule', 'working hours', 'calendar'],
      comingIn: 'Part 2.7',
      description: 'Working hours, grace time, breaks and the holiday calendar.',
    ),
  ]),
  NavSection('Work', [
    NavItem(
      label: 'Tasks',
      path: '/tasks',
      icon: Icons.view_kanban_outlined,
      selectedIcon: Icons.view_kanban_rounded,
      permissions: Perm.anyTasks,
      keywords: ['board', 'todo', 'kanban', 'assignments'],
      comingIn: 'Part 2.8',
      description: 'Task board: To do, In progress, Review and Done.',
    ),
    NavItem(
      label: 'Announcements',
      path: '/announcements',
      icon: Icons.campaign_outlined,
      selectedIcon: Icons.campaign_rounded,
      permissions: Perm.anyAnnouncements,
      keywords: ['news', 'notice', 'broadcast'],
      comingIn: 'Part 2.8',
      description: 'Company and branch announcements.',
    ),
  ]),
  NavSection('Monitoring', [
    NavItem(
      label: 'Cameras',
      path: '/cameras',
      icon: Icons.videocam_outlined,
      selectedIcon: Icons.videocam_rounded,
      permissions: Perm.anyCameras,
      keywords: ['zones', 'seats', 'live view', 'webcam'],
      comingIn: 'Part 3.4',
      description: 'Cameras, seat zones, health and live view.',
    ),
  ]),
  NavSection('Insights', [
    NavItem(
      label: 'Scores',
      path: '/scores',
      icon: Icons.leaderboard_outlined,
      selectedIcon: Icons.leaderboard_rounded,
      permissions: Perm.anyScores,
      keywords: ['efficiency', 'ranking', 'top performer', 'performance'],
      comingIn: 'Part 4.1',
      description: 'Daily efficiency scores, rankings and the top performers.',
    ),
    NavItem(
      label: 'Reports',
      path: '/reports',
      icon: Icons.insert_chart_outlined_rounded,
      selectedIcon: Icons.insert_chart_rounded,
      permissions: Perm.anyReports,
      keywords: ['export', 'pdf', 'excel', 'csv'],
      comingIn: 'Part 4.3',
      description: 'The five reports, as PDF, Excel and CSV.',
    ),
  ]),
  NavSection('Admin', [
    NavItem(
      label: 'Settings',
      path: '/settings',
      icon: Icons.tune_outlined,
      selectedIcon: Icons.tune_rounded,
      permissions: [Perm.settingsManage],
      keywords: ['company', 'branding', 'weights', 'retention', 'preferences'],
      comingIn: 'Part 2.6',
      description: 'Company profile, branding, leave types, score weights and data retention.',
    ),
    NavItem(
      label: 'Audit log',
      path: '/audit',
      icon: Icons.history_rounded,
      selectedIcon: Icons.history_toggle_off_rounded,
      permissions: [Perm.auditView],
      keywords: ['history', 'security', 'activity log'],
      comingIn: 'Part 2.8',
      description: 'Who did what and when, with filters.',
    ),
  ]),
];

/// Every page, including ones outside the side menu.
List<NavItem> get allNavItems => [for (final s in navSections) ...s.items, notificationsItem, profileItem];

/// The menu for this user: only sections with at least one visible page.
List<NavSection> sectionsFor(Me me) => [
      for (final s in navSections)
        if (s.items.any((i) => i.visibleFor(me))) NavSection(s.title, s.items.where((i) => i.visibleFor(me)).toList()),
    ];

NavItem? navItemFor(String location) {
  NavItem? best;
  for (final item in allNavItems) {
    if (location == item.path || location.startsWith('${item.path}/')) {
      if (best == null || item.path.length > best.path.length) best = item;
    }
  }
  return best;
}

/// Menu group of a page, e.g. "People" for Employees. Null for pages outside the menu.
String? sectionOf(NavItem item) {
  for (final s in navSections) {
    if (s.items.any((i) => i.path == item.path)) return s.title;
  }
  return null;
}
