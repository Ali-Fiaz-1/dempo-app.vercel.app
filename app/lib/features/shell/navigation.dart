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
      permissions: [Perm.monitoringView],
      keywords: ['who is in', 'status', 'monitoring', 'presence', 'screen', 'view live'],
      description: 'Who is in, working, resting or away right now, with screen and webcam viewing.',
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
      label: 'Teams',
      path: '/teams',
      icon: Icons.diversity_3_outlined,
      selectedIcon: Icons.diversity_3_rounded,
      permissions: Perm.anyTeams,
      keywords: ['group', 'lead', 'team lead', 'members'],
      description: 'Teams with a lead; a Team Lead sees only their own team.',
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
      label: 'Register faces',
      path: '/faces',
      icon: Icons.face_outlined,
      selectedIcon: Icons.face_rounded,
      permissions: Perm.anyEmployees,
      keywords: ['face', 'biometric', 'enrol', 'reset'],
      description: 'Who has registered their face for check-in, and the HR reset.',
    ),
    NavItem(
      label: 'Accounts & access',
      path: '/users',
      icon: Icons.admin_panel_settings_outlined,
      selectedIcon: Icons.admin_panel_settings_rounded,
      permissions: Perm.anyUsers,
      keywords: ['accounts', 'permissions', 'invite', 'access'],
    ),
  ]),
  NavSection('Time', [
    NavItem(
      label: 'Calendar',
      path: '/calendar',
      icon: Icons.calendar_month_outlined,
      selectedIcon: Icons.calendar_month_rounded,
      keywords: ['month', 'schedule', 'shift', 'holiday', 'leave', 'meeting', 'due'],
      description: 'Your shifts, meetings, leave, holidays and task dates.',
    ),
    NavItem(
      label: 'Attendance',
      path: '/attendance',
      icon: Icons.fact_check_outlined,
      selectedIcon: Icons.fact_check_rounded,
      permissions: Perm.anyAttendance,
      keywords: ['check in', 'check out', 'timesheet', 'overtime', 'late'],
    ),
    NavItem(
      label: 'Check-in desk',
      path: '/kiosk',
      icon: Icons.tablet_android_outlined,
      selectedIcon: Icons.tablet_android_rounded,
      permissions: [Perm.attendanceManage],
      keywords: ['face', 'door', 'tablet', 'check in'],
      description: 'Face check-in screen for the door.',
    ),
    NavItem(
      label: 'Leave',
      path: '/leave',
      icon: Icons.beach_access_outlined,
      selectedIcon: Icons.beach_access_rounded,
      permissions: Perm.anyLeave,
      keywords: ['holiday', 'time off', 'vacation', 'balance'],
    ),
    NavItem(
      label: 'Shifts & holidays',
      path: '/shifts',
      icon: Icons.event_note_outlined,
      selectedIcon: Icons.event_note_rounded,
      permissions: [Perm.attendanceSettings],
      keywords: ['schedule', 'working hours', 'calendar'],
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
      description: 'Task board: To do, In progress, Review and Done.',
    ),
    NavItem(
      label: 'My Wallet',
      path: '/wallet',
      icon: Icons.account_balance_wallet_outlined,
      selectedIcon: Icons.account_balance_wallet_rounded,
      keywords: ['salary', 'pay', 'money', 'absent', 'days worked', 'take home'],
      description: 'Your salary, days worked, absences and tasks for the month.',
    ),
    NavItem(
      label: 'Meetings',
      path: '/meetings',
      icon: Icons.event_outlined,
      selectedIcon: Icons.event_rounded,
      permissions: Perm.anyMeetings,
      keywords: ['meeting', 'invite', 'zoom', 'google meet', 'calendar', 'call'],
      description: 'Meetings with a video link: invite a department, team, group or one person.',
    ),
    NavItem(
      label: 'Team chat',
      path: '/chat',
      icon: Icons.forum_outlined,
      selectedIcon: Icons.forum_rounded,
      keywords: ['message', 'talk', 'colleagues', 'dm'],
      description: 'Chat with everyone, your branch or one colleague.',
    ),
    NavItem(
      label: 'Recognition',
      path: '/recognition',
      icon: Icons.emoji_events_outlined,
      selectedIcon: Icons.emoji_events_rounded,
      keywords: ['praise', 'award', 'thanks', 'good work', 'badge'],
      description: 'Praise for good work.',
    ),
    NavItem(
      label: 'Games',
      path: '/games',
      icon: Icons.sports_esports_outlined,
      selectedIcon: Icons.sports_esports_rounded,
      keywords: ['snake', '2048', 'memory', 'break', 'play', 'fun'],
      description: 'Snake, 2048 and Memory match with a leaderboard.',
    ),
    NavItem(
      label: 'Announcements',
      path: '/announcements',
      icon: Icons.campaign_outlined,
      selectedIcon: Icons.campaign_rounded,
      permissions: Perm.anyAnnouncements,
      keywords: ['news', 'notice', 'broadcast'],
      description: 'Company and branch announcements.',
    ),
  ]),
  NavSection('Monitoring', [
    NavItem(
      label: 'My webcam',
      path: '/webcam',
      icon: Icons.laptop_chromebook_outlined,
      selectedIcon: Icons.laptop_chromebook_rounded,
      permissions: [Perm.monitoringSelf],
      keywords: ['camera', 'posture', 'laptop', 'work from home'],
      description: 'Use this device\'s camera for posture and activity.',
    ),
    NavItem(
      label: 'Cameras',
      path: '/cameras',
      icon: Icons.videocam_outlined,
      selectedIcon: Icons.videocam_rounded,
      permissions: Perm.anyCameras,
      keywords: ['zones', 'seats', 'live view', 'webcam', 'health'],
      description: 'Cameras, seat areas, health and live view.',
    ),
  ]),
  NavSection('Insights', [
    NavItem(
      label: 'Office TV',
      path: '/wall',
      icon: Icons.tv_outlined,
      selectedIcon: Icons.tv_rounded,
      permissions: [Perm.monitoringView],
      keywords: ['tv', 'screen', 'office', 'office TV', 'dashboard', 'live'],
      description: 'Full-screen live status for a TV in the office.',
    ),
    NavItem(
      label: 'Alerts',
      path: '/alerts',
      icon: Icons.notification_important_outlined,
      selectedIcon: Icons.notification_important_rounded,
      permissions: Perm.anyAlerts,
      keywords: ['inactivity', 'posture', 'score drop', 'restricted', 'acknowledge', 'history'],
      description: 'Past alerts. Filter them and mark them as seen.',
    ),
    NavItem(
      label: 'Suggestions',
      path: '/suggestions',
      icon: Icons.auto_awesome_outlined,
      selectedIcon: Icons.auto_awesome_rounded,
      permissions: [Perm.aiView],
      keywords: ['advice', 'prediction', 'recommendation', 'agent', 'rules'],
      description: 'Simple advice based on the numbers. Accept, dismiss or finish each tip.',
    ),
    NavItem(
      label: 'Scores',
      path: '/scores',
      icon: Icons.leaderboard_outlined,
      selectedIcon: Icons.leaderboard_rounded,
      permissions: Perm.anyScores,
      keywords: ['efficiency', 'ranking', 'top performer', 'performance', 'goal', 'breakdown'],
      description: 'Each person\'s daily score and who is doing best.',
    ),
    NavItem(
      label: 'Reports',
      path: '/reports',
      icon: Icons.insert_chart_outlined_rounded,
      selectedIcon: Icons.insert_chart_rounded,
      permissions: Perm.anyReports,
      keywords: ['export', 'pdf', 'excel', 'csv'],
      description: 'Performance, employee, attendance, task and posture reports, as PDF, Excel and CSV.',
    ),
  ]),
  NavSection('Admin', [
    NavItem(
      label: 'Settings',
      path: '/settings',
      icon: Icons.tune_outlined,
      selectedIcon: Icons.tune_rounded,
      permissions: [Perm.settingsManage],
      keywords: ['company', 'branding', 'weights', 'retention', 'preferences', 'setup'],
    ),
    NavItem(
      label: 'Activity history',
      path: '/audit',
      icon: Icons.history_rounded,
      selectedIcon: Icons.history_toggle_off_rounded,
      permissions: [Perm.auditView],
      keywords: ['history', 'security', 'activity log'],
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
