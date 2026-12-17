import 'package:flutter/foundation.dart';
import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../features/account/monitoring_notice_screen.dart';
import '../features/account/set_password_screen.dart';
import '../features/auth/auth_controller.dart';
import '../features/auth/forgot_password_screen.dart';
import '../features/auth/login_screen.dart';
import '../features/attendance/attendance_screen.dart';
import '../features/branches/branches_screen.dart';
import '../features/leave/leave_screen.dart';
import '../features/settings/settings_screen.dart';
import '../features/shifts/shifts_screen.dart';
import '../features/users/users_screen.dart';
import '../features/dashboard/dashboard_screen.dart';
import '../features/employees/employees_screen.dart';
import '../features/profile/profile_screen.dart';
import '../features/announcements/announcements_screen.dart';
import '../features/face/face_enrolment_screen.dart';
import '../features/face/kiosk_screen.dart';
import '../features/monitoring/cameras_screen.dart';
import '../features/monitoring/live_board_screen.dart';
import '../features/monitoring/webcam_screen.dart';
import '../features/audit/audit_screen.dart';
import '../features/notifications/notifications_screen.dart';
import '../features/tasks/tasks_screen.dart';
import '../features/wallet/wallet_screen.dart';
import '../features/chat/chat_screen.dart';
import '../features/games/games_screen.dart';
import '../features/shell/app_shell.dart';
import '../features/alerts/alerts_screen.dart';
import '../features/scores/scores_screen.dart';
import '../features/wall/wall_screen.dart';
import '../features/reports/reports_screen.dart';
import '../features/suggestions/suggestions_screen.dart';
import '../features/shell/coming_soon_screen.dart';
import '../features/shell/navigation.dart';
import '../features/shell/splash_screen.dart';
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
      final isLink = location == '/set-password' || location == '/reset-password';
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
      GoRoute(path: '/forgot-password', pageBuilder: (_, _) => page(const ForgotPasswordScreen())),
      GoRoute(
        path: '/set-password',
        pageBuilder: (_, state) => page(SetPasswordScreen(token: state.uri.queryParameters['token'], isNewAccount: true)),
      ),
      GoRoute(
        path: '/reset-password',
        pageBuilder: (_, state) => page(SetPasswordScreen(token: state.uri.queryParameters['token'], isNewAccount: false)),
      ),
      GoRoute(path: '/monitoring-notice', pageBuilder: (_, _) => page(const MonitoringNoticeScreen())),
      GoRoute(path: '/wall', pageBuilder: (_, _) => page(const WallScreen())),
      ShellRoute(
        builder: (context, state, child) => AppShell(location: state.matchedLocation, child: child),
        routes: [
          GoRoute(path: '/dashboard', pageBuilder: (_, _) => page(const DashboardScreen())),
          GoRoute(path: '/branches', pageBuilder: (_, _) => page(const BranchesScreen())),
          GoRoute(path: '/attendance', pageBuilder: (_, _) => page(const AttendanceScreen())),
          GoRoute(path: '/tasks', pageBuilder: (_, _) => page(const TasksScreen())),
          GoRoute(path: '/wallet', pageBuilder: (_, _) => page(const WalletScreen())),
          GoRoute(path: '/chat', pageBuilder: (_, _) => page(const ChatScreen())),
          GoRoute(path: '/games', pageBuilder: (_, _) => page(const GamesScreen())),
          GoRoute(path: '/announcements', pageBuilder: (_, _) => page(const AnnouncementsScreen())),
          GoRoute(path: '/notifications', pageBuilder: (_, _) => page(const NotificationsScreen())),
          GoRoute(path: '/audit', pageBuilder: (_, _) => page(const AuditScreen())),
          GoRoute(path: '/faces', pageBuilder: (_, _) => page(const FaceEnrolmentScreen())),
          GoRoute(path: '/kiosk', pageBuilder: (_, _) => page(const KioskScreen())),
          GoRoute(path: '/webcam', pageBuilder: (_, _) => page(const WebcamScreen())),
          GoRoute(path: '/live', pageBuilder: (_, _) => page(const LiveBoardScreen())),
          GoRoute(path: '/cameras', pageBuilder: (_, _) => page(const CamerasScreen())),
          GoRoute(path: '/leave', pageBuilder: (_, _) => page(const LeaveScreen())),
          GoRoute(path: '/shifts', pageBuilder: (_, _) => page(const ShiftsScreen())),
          GoRoute(path: '/users', pageBuilder: (_, _) => page(const UsersScreen())),
          GoRoute(path: '/settings', pageBuilder: (_, _) => page(const SettingsScreen())),
          GoRoute(path: '/scores', pageBuilder: (_, _) => page(const ScoresScreen())),
          GoRoute(path: '/alerts', pageBuilder: (_, _) => page(const AlertsScreen())),
          GoRoute(path: '/reports', pageBuilder: (_, _) => page(const ReportsScreen())),
          GoRoute(path: '/suggestions', pageBuilder: (_, _) => page(const SuggestionsScreen())),
          GoRoute(
            path: '/employees',
            pageBuilder: (_, state) => page(EmployeesScreen(initialSearch: state.uri.queryParameters['q'])),
          ),
          GoRoute(path: '/profile', pageBuilder: (_, _) => page(const ProfileScreen())),
          // Pages that later parts build. Each shows what it will do and which part builds it.
          for (final item in allNavItems.where((i) => !i.ready))
            GoRoute(path: item.path, pageBuilder: (_, _) => page(ComingSoonScreen(item: item))),
        ],
      ),
    ],
  );
});
