import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:intl/intl.dart';

import '../../core/api_client.dart';
import '../../core/models.dart';
import '../../core/permissions.dart';
import '../../core/providers.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import '../auth/auth_controller.dart';

final dashboardSummaryProvider = FutureProvider.autoDispose<DashboardSummary>((ref) async {
  final data = await ref.watch(apiClientProvider).get('/dashboard/summary') as Map<String, dynamic>;
  return DashboardSummary.fromJson(data);
});

/// Dashboard per role. Phase 1 shows the headline counts; attendance, efficiency and
/// alerts widgets are filled in Phases 2 and 3 (DASH-01 to DASH-05).
class DashboardScreen extends ConsumerWidget {
  const DashboardScreen({super.key});

  String _greeting() {
    final hour = DateTime.now().hour;
    if (hour < 12) return 'Good morning';
    if (hour < 17) return 'Good afternoon';
    return 'Good evening';
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final me = ref.watch(currentUserProvider);
    final summary = ref.watch(dashboardSummaryProvider);
    final isEmployee = me.role.scope == 'self';

    return RefreshIndicator(
      onRefresh: () => ref.refresh(dashboardSummaryProvider.future),
      child: ListView(
        padding: const EdgeInsets.all(24),
        children: [
          PageHeader(
            title: '${_greeting()}, ${me.firstName}',
            subtitle: '${me.role.name}${me.branch != null ? ' · ${me.role.scope == 'all' ? 'All branches' : me.branch!.name}' : ''}'
                ' · ${DateFormat('EEEE, d MMMM y').format(DateTime.now())}',
          ),
          const SizedBox(height: 24),
          summary.when(
            loading: () => const Column(children: [SkeletonCards(), SizedBox(height: 24), SkeletonList(rows: 5)]),
            error: (error, _) => ErrorView(message: friendlyError(error), onRetry: () => ref.invalidate(dashboardSummaryProvider)),
            data: (data) => isEmployee ? _EmployeeDashboard(me: me) : _ManagerDashboard(me: me, data: data),
          ),
        ],
      ),
    );
  }
}

class _ManagerDashboard extends StatelessWidget {
  const _ManagerDashboard({required this.me, required this.data});

  final Me me;
  final DashboardSummary data;

  @override
  Widget build(BuildContext context) {
    final cards = [
      StatCard(label: 'Total employees', value: '${data.totalEmployees}', icon: Icons.groups_rounded, caption: '${data.departments} departments'),
      StatCard(label: 'Active employees', value: '${data.activeEmployees}', icon: Icons.verified_user_outlined, color: AppColors.accent),
      StatCard(label: 'On leave', value: '${data.onLeave}', icon: Icons.beach_access_outlined, color: AppColors.warning),
      StatCard(
        label: data.scope == 'all' ? 'Active branches' : 'My branch',
        value: data.scope == 'all' ? '${data.branches}' : (me.branch?.name ?? '—'),
        icon: Icons.apartment_rounded,
        color: AppColors.purple,
      ),
    ];

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        _ResponsiveGrid(minTileWidth: 240, children: cards),
        const SizedBox(height: 20),
        _ResponsiveGrid(
          minTileWidth: 360,
          children: [
            SectionCard(
              title: 'Quick actions',
              child: Wrap(
                spacing: 10,
                runSpacing: 10,
                children: [
                  if (me.canAny(Perm.anyEmployees))
                    OutlinedButton.icon(
                      onPressed: () => context.go('/employees'),
                      icon: const Icon(Icons.groups_outlined),
                      label: const Text('View employees'),
                    ),
                  if (me.canAny(Perm.anyBranches))
                    OutlinedButton.icon(
                      onPressed: () => context.go('/branches'),
                      icon: const Icon(Icons.apartment_outlined),
                      label: const Text('View branches'),
                    ),
                ],
              ),
            ),
            const SectionCard(
              title: 'Coming in the next phases',
              child: Column(
                children: [
                  _Upcoming(icon: Icons.event_available_outlined, label: 'Attendance overview and live status board', phase: 'Phase 2'),
                  _Upcoming(icon: Icons.videocam_outlined, label: 'Camera posture and activity monitoring', phase: 'Phase 2'),
                  _Upcoming(icon: Icons.speed_rounded, label: 'Efficiency trend, rankings and low performers', phase: 'Phase 3'),
                  _Upcoming(icon: Icons.notifications_active_outlined, label: 'Real-time alerts and AI suggestions', phase: 'Phase 3'),
                ],
              ),
            ),
          ],
        ),
      ],
    );
  }
}

class _EmployeeDashboard extends StatelessWidget {
  const _EmployeeDashboard({required this.me});

  final Me me;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        _ResponsiveGrid(
          minTileWidth: 240,
          children: [
            StatCard(label: 'Employee ID', value: me.employeeCode ?? '—', icon: Icons.badge_outlined),
            StatCard(label: 'Branch', value: me.branch?.name ?? '—', icon: Icons.apartment_rounded, color: AppColors.purple),
            const StatCard(label: 'My efficiency', value: '—', icon: Icons.speed_rounded, color: AppColors.accent, caption: 'Starts in Phase 3'),
            const StatCard(label: 'My tasks', value: '—', icon: Icons.task_alt_rounded, color: AppColors.warning, caption: 'Starts in Phase 2'),
          ],
        ),
        const SizedBox(height: 20),
        SectionCard(
          title: 'My profile',
          trailing: TextButton(onPressed: () => context.go('/profile'), child: const Text('Open')),
          child: Row(
            children: [
              AppAvatar(name: me.fullName, url: me.avatarUrl, size: 56),
              const SizedBox(width: 16),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(me.fullName, style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w600)),
                    Text(me.email, style: TextStyle(color: context.colors.textSecondary)),
                  ],
                ),
              ),
            ],
          ),
        ),
      ],
    );
  }
}

class _Upcoming extends StatelessWidget {
  const _Upcoming({required this.icon, required this.label, required this.phase});

  final IconData icon;
  final String label;
  final String phase;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: Row(
        children: [
          Icon(icon, size: 20, color: context.colors.textSecondary),
          const SizedBox(width: 12),
          Expanded(child: Text(label)),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
            decoration: BoxDecoration(color: context.colors.surfaceHigh, borderRadius: BorderRadius.circular(6)),
            child: Text(phase, style: TextStyle(fontSize: 11, color: context.colors.textSecondary)),
          ),
        ],
      ),
    );
  }
}

/// Lays children out in equal columns that wrap on narrow screens.
class _ResponsiveGrid extends StatelessWidget {
  const _ResponsiveGrid({required this.children, required this.minTileWidth});

  final List<Widget> children;
  final double minTileWidth;

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(
      builder: (context, constraints) {
        const gap = 16.0;
        final columns = (constraints.maxWidth / minTileWidth).floor().clamp(1, children.length);
        final width = (constraints.maxWidth - gap * (columns - 1)) / columns;
        return Wrap(
          spacing: gap,
          runSpacing: gap,
          children: [for (final child in children) SizedBox(width: width, child: child)],
        );
      },
    );
  }
}
