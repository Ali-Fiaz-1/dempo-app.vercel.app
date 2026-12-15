import 'package:flutter/foundation.dart';
import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../features/account/monitoring_notice_screen.dart';
import '../features/account/set_password_screen.dart';
import '../features/auth/auth_controller.dart';
import '../features/auth/forgot_password_screen.dart';
import '../features/auth/login_screen.dart';
import '../features/branches/branches_screen.dart';
import '../features/settings/settings_screen.dart';
import '../features/users/users_screen.dart';
import '../features/dashboard/dashboard_screen.dart';
import '../features/employees/employees_screen.dart';
import '../features/profile/profile_screen.dart';
import '../features/shell/app_shell.dart';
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
      GoRoute(path: '/splash', pageBuilder: (_, __) => page(const SplashScreen())),
      GoRoute(path: '/login', pageBuilder: (_, __) => page(const LoginScreen())),
      GoRoute(path: '/forgot-password', pageBuilder: (_, __) => page(const ForgotPasswordScreen())),
      GoRoute(
        path: '/set-password',
        pageBuilder: (_, state) => page(SetPasswordScreen(token: state.uri.queryParameters['token'], isNewAccount: true)),
      ),
      GoRoute(
        path: '/reset-password',
        pageBuilder: (_, state) => page(SetPasswordScreen(token: state.uri.queryParameters['token'], isNewAccount: false)),
      ),
      GoRoute(path: '/monitoring-notice', pageBuilder: (_, __) => page(const MonitoringNoticeScreen())),
      ShellRoute(
        builder: (context, state, child) => AppShell(location: state.matchedLocation, child: child),
        routes: [
          GoRoute(path: '/dashboard', pageBuilder: (_, __) => page(const DashboardScreen())),
          GoRoute(path: '/branches', pageBuilder: (_, __) => page(const BranchesScreen())),
          GoRoute(path: '/users', pageBuilder: (_, __) => page(const UsersScreen())),
          GoRoute(path: '/settings', pageBuilder: (_, __) => page(const SettingsScreen())),
          GoRoute(
            path: '/employees',
            pageBuilder: (_, state) => page(EmployeesScreen(initialSearch: state.uri.queryParameters['q'])),
          ),
          GoRoute(path: '/profile', pageBuilder: (_, __) => page(const ProfileScreen())),
          // Pages that later parts build. Each shows what it will do and which part builds it.
          for (final item in allNavItems.where((i) => !i.ready))
            GoRoute(path: item.path, pageBuilder: (_, __) => page(ComingSoonScreen(item: item))),
        ],
      ),
    ],
  );
});
