import 'package:flutter/foundation.dart';
import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../features/account/monitoring_notice_screen.dart' deferred as notice;
import '../features/account/activate_screen.dart' deferred as activate;
import '../features/account/set_password_screen.dart' deferred as setpassword;
import '../features/auth/auth_controller.dart';
import '../features/auth/forgot_password_screen.dart' deferred as forgot;
import '../features/auth/login_screen.dart';
import '../features/attendance/attendance_screen.dart';
import '../features/branches/branches_screen.dart' deferred as branches;
import '../features/leave/leave_screen.dart' deferred as leave;
import '../features/settings/settings_screen.dart' deferred as settings;
import '../features/shifts/shifts_screen.dart' deferred as shifts;
import '../features/users/users_screen.dart' deferred as users;
import '../features/dashboard/dashboard_screen.dart';
import '../features/employees/employees_screen.dart' deferred as employees;
import '../features/profile/profile_screen.dart' deferred as profile;
import '../features/announcements/announcements_screen.dart';
import '../features/meetings/meetings_screen.dart' deferred as meetings;
import '../features/calendar/calendar_screen.dart' deferred as calendar;
import '../features/recognition/recognition_screen.dart';
import '../features/teams/teams_screen.dart' deferred as teams;
import '../features/face/face_enrolment_screen.dart' deferred as faces;
import '../features/face/kiosk_screen.dart' deferred as kiosk;
import '../features/monitoring/cameras_screen.dart' deferred as cameras;
import '../features/monitoring/live_board_screen.dart' deferred as live;
import '../features/monitoring/webcam_screen.dart' deferred as webcam;
import '../features/audit/audit_screen.dart' deferred as audit;
import '../features/notifications/notifications_screen.dart' deferred as notifications;
import '../features/tasks/tasks_screen.dart' deferred as tasks;
import '../features/wallet/wallet_screen.dart' deferred as wallet;
import '../features/chat/chat_screen.dart' deferred as chat;
import '../features/games/games_screen.dart' deferred as games;
import '../features/shell/app_shell.dart';
import '../features/alerts/alerts_screen.dart';
import '../features/scores/scores_screen.dart' deferred as scores;
import '../features/wall/wall_screen.dart' deferred as wall;
import '../features/reports/reports_screen.dart' deferred as reports;
import '../features/suggestions/suggestions_screen.dart' deferred as suggestions;
import '../features/shell/coming_soon_screen.dart';
import '../features/shell/navigation.dart';
import '../features/shell/splash_screen.dart';
import 'lazy.dart';
import 'permissions.dart';

final routerProvider = Provider<GoRouter>((ref) {
  final auth = ValueNotifier<AuthState>(ref.read(authControllerProvider));
  ref.listen<AuthState>(authControllerProvider, (_, next) => auth.value = next);
  ref.onDispose(auth.dispose);

  NoTransitionPage<void> page(Widget child) => NoTransitionPage(child: child);

  return GoRouter(
    initialLocation: '/dashboard',
    refreshListenable: auth,
    debugLogDiagnostics: kDebugMode,
    redirect: (context, state) {
      final location = state.matchedLocation;
      final isLink = location == '/set-password' || location == '/reset-password' || location == '/activate';
      final isPublic = location == '/login' || location == '/forgot-password' || isLink;
      final current = auth.value;

      if (current is AuthLoading) return location == '/splash' ? null : (isLink ? null : '/splash');
      if (current is Unauthenticated) return isPublic ? null : '/login';

      final me = (current as Authenticated).me;
      if (isLink) return null; // an emailed link works even while another person is signed in
      if (me.needsMonitoringNotice) return location == '/monitoring-notice' ? null : '/monitoring-notice';
      if (location == '/monitoring-notice') return '/dashboard';
      if (isPublic || location == '/splash') return '/dashboard';
      if (location.startsWith('/branches') && !me.canAny(Perm.anyBranches)) return '/dashboard';
      if (location.startsWith('/employees') && !me.canAny(Perm.anyEmployees)) return '/dashboard';
      final item = navItemFor(location);
      if (item != null && !item.visibleFor(me)) return '/dashboard';
      return null;
    },
    routes: [
      GoRoute(path: '/splash', pageBuilder: (_, _) => page(const SplashScreen())),
      GoRoute(path: '/login', pageBuilder: (_, _) => page(const LoginScreen())),
      GoRoute(path: '/forgot-password', pageBuilder: (_, _) => page(LazyPage(key: const ValueKey('forgot'), load: forgot.loadLibrary, build: () => forgot.ForgotPasswordScreen()))),
      GoRoute(
        path: '/set-password',
        pageBuilder: (_, state) => page(LazyPage(key: const ValueKey('setpassword'), load: setpassword.loadLibrary, build: () => setpassword.SetPasswordScreen(token: state.uri.queryParameters['token'], isNewAccount: true))),
      ),
      GoRoute(
        path: '/reset-password',
        pageBuilder: (_, state) => page(LazyPage(key: const ValueKey('setpassword'), load: setpassword.loadLibrary, build: () => setpassword.SetPasswordScreen(token: state.uri.queryParameters['token'], isNewAccount: false))),
      ),
      GoRoute(path: '/activate', pageBuilder: (_, state) => page(LazyPage(key: const ValueKey('activate'), load: activate.loadLibrary, build: () => activate.ActivateScreen(token: state.uri.queryParameters['token'])))),
      GoRoute(path: '/monitoring-notice', pageBuilder: (_, _) => page(LazyPage(key: const ValueKey('notice'), load: notice.loadLibrary, build: () => notice.MonitoringNoticeScreen()))),
      GoRoute(path: '/wall', pageBuilder: (_, _) => page(LazyPage(key: const ValueKey('wall'), load: wall.loadLibrary, build: () => wall.WallScreen()))),
      ShellRoute(
        builder: (context, state, child) => AppShell(location: state.matchedLocation, child: child),
        routes: [
          GoRoute(path: '/dashboard', pageBuilder: (_, _) => page(const DashboardScreen())),
          GoRoute(path: '/branches', pageBuilder: (_, _) => page(LazyPage(key: const ValueKey('branches'), load: branches.loadLibrary, build: () => branches.BranchesScreen()))),
          GoRoute(path: '/attendance', pageBuilder: (_, _) => page(const AttendanceScreen())),
          GoRoute(path: '/tasks', pageBuilder: (_, _) => page(LazyPage(key: const ValueKey('tasks'), load: tasks.loadLibrary, build: () => tasks.TasksScreen()))),
          GoRoute(path: '/wallet', pageBuilder: (_, _) => page(LazyPage(key: const ValueKey('wallet'), load: wallet.loadLibrary, build: () => wallet.WalletScreen()))),
          GoRoute(path: '/chat', pageBuilder: (_, _) => page(LazyPage(key: const ValueKey('chat'), load: chat.loadLibrary, build: () => chat.ChatScreen()))),
          GoRoute(path: '/games', pageBuilder: (_, _) => page(LazyPage(key: const ValueKey('games'), load: games.loadLibrary, build: () => games.GamesScreen()))),
          GoRoute(path: '/meetings', pageBuilder: (_, _) => page(LazyPage(key: const ValueKey('meetings'), load: meetings.loadLibrary, build: () => meetings.MeetingsScreen()))),
          GoRoute(path: '/calendar', pageBuilder: (_, _) => page(LazyPage(key: const ValueKey('calendar'), load: calendar.loadLibrary, build: () => calendar.CalendarScreen()))),
          GoRoute(path: '/recognition', pageBuilder: (_, _) => page(const RecognitionScreen())),
          GoRoute(path: '/teams', pageBuilder: (_, _) => page(LazyPage(key: const ValueKey('teams'), load: teams.loadLibrary, build: () => teams.TeamsScreen()))),
          GoRoute(path: '/announcements', pageBuilder: (_, _) => page(const AnnouncementsScreen())),
          GoRoute(path: '/notifications', pageBuilder: (_, _) => page(LazyPage(key: const ValueKey('notifications'), load: notifications.loadLibrary, build: () => notifications.NotificationsScreen()))),
          GoRoute(path: '/audit', pageBuilder: (_, _) => page(LazyPage(key: const ValueKey('audit'), load: audit.loadLibrary, build: () => audit.AuditScreen()))),
          GoRoute(path: '/faces', pageBuilder: (_, _) => page(LazyPage(key: const ValueKey('faces'), load: faces.loadLibrary, build: () => faces.FaceEnrolmentScreen()))),
          GoRoute(path: '/kiosk', pageBuilder: (_, _) => page(LazyPage(key: const ValueKey('kiosk'), load: kiosk.loadLibrary, build: () => kiosk.KioskScreen()))),
          GoRoute(path: '/webcam', pageBuilder: (_, _) => page(LazyPage(key: const ValueKey('webcam'), load: webcam.loadLibrary, build: () => webcam.WebcamScreen()))),
          GoRoute(path: '/live', pageBuilder: (_, _) => page(LazyPage(key: const ValueKey('live'), load: live.loadLibrary, build: () => live.LiveBoardScreen()))),
          GoRoute(path: '/cameras', pageBuilder: (_, _) => page(LazyPage(key: const ValueKey('cameras'), load: cameras.loadLibrary, build: () => cameras.CamerasScreen()))),
          GoRoute(path: '/leave', pageBuilder: (_, _) => page(LazyPage(key: const ValueKey('leave'), load: leave.loadLibrary, build: () => leave.LeaveScreen()))),
          GoRoute(path: '/shifts', pageBuilder: (_, _) => page(LazyPage(key: const ValueKey('shifts'), load: shifts.loadLibrary, build: () => shifts.ShiftsScreen()))),
          GoRoute(path: '/users', pageBuilder: (_, _) => page(LazyPage(key: const ValueKey('users'), load: users.loadLibrary, build: () => users.UsersScreen()))),
          GoRoute(path: '/settings', pageBuilder: (_, _) => page(LazyPage(key: const ValueKey('settings'), load: settings.loadLibrary, build: () => settings.SettingsScreen()))),
          GoRoute(path: '/scores', pageBuilder: (_, _) => page(LazyPage(key: const ValueKey('scores'), load: scores.loadLibrary, build: () => scores.ScoresScreen()))),
          GoRoute(path: '/alerts', pageBuilder: (_, _) => page(const AlertsScreen())),
          GoRoute(path: '/reports', pageBuilder: (_, _) => page(LazyPage(key: const ValueKey('reports'), load: reports.loadLibrary, build: () => reports.ReportsScreen()))),
          GoRoute(path: '/suggestions', pageBuilder: (_, _) => page(LazyPage(key: const ValueKey('suggestions'), load: suggestions.loadLibrary, build: () => suggestions.SuggestionsScreen()))),
          GoRoute(
            path: '/employees',
            pageBuilder: (_, state) => page(LazyPage(key: const ValueKey('employees'), load: employees.loadLibrary, build: () => employees.EmployeesScreen(initialSearch: state.uri.queryParameters['q']))),
          ),
          GoRoute(path: '/profile', pageBuilder: (_, _) => page(LazyPage(key: const ValueKey('profile'), load: profile.loadLibrary, build: () => profile.ProfileScreen()))),
          // Pages that later parts build. Each shows what it will do and which part builds it.
          for (final item in allNavItems.where((i) => !i.ready))
            GoRoute(path: item.path, pageBuilder: (_, _) => page(ComingSoonScreen(item: item))),
        ],
      ),
    ],
  );
});
