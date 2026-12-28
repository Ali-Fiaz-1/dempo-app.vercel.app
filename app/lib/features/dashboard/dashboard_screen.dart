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
import '../assistant/assistant_panel.dart';
import '../auth/auth_controller.dart';
import '../recognition/recognition_screen.dart';
import '../shell/navigation.dart';
import '../alerts/alerts_screen.dart';
import '../suggestions/suggestions_screen.dart';
import '../scores/scores_widgets.dart';
import 'dashboard_charts.dart';
import 'dashboard_sections.dart';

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
      onRefresh: () async {
        ref.invalidate(hrDashboardProvider);
        ref.invalidate(myDashboardProvider);
        ref.invalidate(dashboardSummaryProvider);
        ref.invalidate(dashboardChartsProvider);
        await ref.read(dashboardSummaryProvider.future);
      },
      child: ListView(
        padding: const EdgeInsets.all(24),
        children: [
          if (isEmployee) _Welcome(me: me) else _BranchHeading(me: me, greeting: _greeting()),
          const SizedBox(height: 18),
          summary.when(
            loading: () => const Column(children: [SkeletonCards(), SizedBox(height: 24), SkeletonList(rows: 5)]),
            error: (error, _) => ErrorView(message: friendlyError(error), onRetry: () => ref.invalidate(dashboardSummaryProvider)),
            data: (data) => isEmployee ? _EmployeeDashboard(me: me) : _ManagerDashboard(me: me, data: data),
          ),
          const SizedBox(height: 20),
          _QuickStart(me: me),
        ],
      ),
    );
  }
}

/// Figma heading of the manager dashboard: the branch name with a list icon.
class _BranchHeading extends StatelessWidget {
  const _BranchHeading({required this.me, required this.greeting});

  final Me me;
  final String greeting;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final name = me.branch?.name ?? '';
    // "Karachi Branch" and "Lahore Head Office" already say what they are; only a bare city name gets "Branch" added.
    final title = me.role.scope == 'all' || me.branch == null ? 'All Branches' : (RegExp(r'(branch|office)$', caseSensitive: false).hasMatch(name) ? name : '$name Branch');
    return Appear(
      child: Row(
        children: [
          Icon(Icons.segment_rounded, size: 26, color: c.textPrimary),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(title, style: context.text.headlineSmall?.copyWith(fontWeight: FontWeight.w800, letterSpacing: -0.4)),
                Text('$greeting, ${me.firstName} · ${DateFormat('EEEE, d MMMM y').format(DateTime.now())}', style: TextStyle(color: c.textSecondary, fontSize: 13)),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

/// Figma heading of the employee dashboard: photo, "Welcome back" and the job title.
class _Welcome extends StatelessWidget {
  const _Welcome({required this.me});

  final Me me;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Appear(
      child: Row(
        children: [
          AppAvatar(name: me.fullName, url: me.avatarUrl, size: 72),
          const SizedBox(width: 18),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('Welcome back, ${me.fullName}', style: context.text.headlineSmall?.copyWith(fontWeight: FontWeight.w800, letterSpacing: -0.4)),
                const SizedBox(height: 2),
                Text(me.role.name, style: TextStyle(color: c.textSecondary, fontSize: 15)),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _ManagerDashboard extends ConsumerWidget {
  const _ManagerDashboard({required this.me, required this.data});

  final Me me;
  final DashboardSummary data;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final charts = ref.watch(dashboardChartsProvider).value;
    final change = charts?.change;
    final moved = change != null && change.abs() >= 0.05;
    String percent(double? v) => v == null ? '—' : '${v.toStringAsFixed(v == v.roundToDouble() ? 0 : 1)}%';

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        CardGrid(children: [
          FigureCard(label: 'Total Employees', value: '${data.totalEmployees}', caption: '${data.activeEmployees} active · ${data.departments} departments', onTap: () => context.go('/employees')),
          FigureCard(label: 'Present Today', value: charts == null ? '—' : '${charts.presentToday}', caption: 'checked in, on time or late', onTap: () => context.go('/attendance')),
          FigureCard(
            label: 'Avg. Efficiency',
            value: percent(charts?.average),
            valueColor: AppColors.accent,
            caption: change == null ? 'this week' : (moved ? '${change.abs().toStringAsFixed(1)} ${change > 0 ? 'up' : 'down'} from last week' : 'same as last week'),
            captionColor: !moved ? null : (change > 0 ? AppColors.accent : AppColors.danger),
          ),
          FigureCard(label: 'Tasks Completed', value: percent(charts?.tasksCompleted), caption: 'of tasks due in 30 days', onTap: () => context.go('/tasks')),
        ]),
        const SizedBox(height: 20),
        const DashboardChartsSection(),
        if (me.can(Perm.attendanceManage)) ...[const SizedBox(height: 20), const TodaySection()],
        if (me.can(Perm.scoresView)) ...[const SizedBox(height: 20), TeamScoreCard(onOpen: () => context.go('/scores'))],
        if (me.can(Perm.alertsView)) ...[const SizedBox(height: 20), OpenAlertsCard(onOpen: () => context.go('/alerts'))],
      ],
    );
  }
}

class _EmployeeDashboard extends StatelessWidget {
  const _EmployeeDashboard({required this.me});

  final Me me;

  @override
  Widget build(BuildContext context) => Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (me.can(Perm.scoresSelf)) ...[const MyFigures(), const SizedBox(height: 20)],
          const MyDaySection(),
          const MyRecognitionCard(),
          if (me.can(Perm.scoresSelf)) ...[const SizedBox(height: 20), MyScoreCard(onOpen: () => context.go('/scores'))],
          if (me.can(Perm.alertsSelf)) ...[const SizedBox(height: 20), OpenAlertsCard(onOpen: () => context.go('/alerts'))],
          if (me.can(Perm.aiSelf)) ...[const SizedBox(height: 20), const PredictionCard()],
        ],
      );
}

/// "What do you want to do?": big plain buttons for the everyday jobs of this role, so nobody has to learn the menu first.
class _QuickStart extends ConsumerWidget {
  const _QuickStart({required this.me});

  final Me me;

  static const _employee = [
    ('/attendance', 'Check in or out', Icons.login_rounded),
    ('/leave', 'Ask for leave', Icons.beach_access_rounded),
    ('/tasks', 'My tasks', Icons.task_alt_rounded),
    ('/wallet', 'My wallet (salary)', Icons.account_balance_wallet_rounded),
    ('/scores', 'My score', Icons.speed_rounded),
  ];
  static const _manager = [
    ('/live', 'Who is working now', Icons.sensors_rounded),
    ('/attendance', 'Attendance', Icons.fact_check_rounded),
    ('/leave', 'Approve leave', Icons.beach_access_rounded),
    ('/tasks', 'Tasks', Icons.task_alt_rounded),
    ('/employees', 'Employees', Icons.groups_rounded),
    ('/reports', 'Reports', Icons.assessment_rounded),
    ('/alerts', 'Alerts', Icons.notifications_active_rounded),
  ];

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final c = context.colors;
    final jobs = [
      for (final j in me.role.scope == 'self' ? _employee : _manager)
        if (navItemFor(j.$1)?.visibleFor(me) ?? false) j,
    ];
    return Appear(
      delay: const Duration(milliseconds: 80),
      child: Container(
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(color: c.surface, border: Border.all(color: c.border), borderRadius: BorderRadius.circular(AppRadius.lg)),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text('What do you want to do?', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700, color: c.textPrimary)),
          const SizedBox(height: 10),
          CardGrid(
            minTileWidth: 132,
            maxColumns: 8,
            gap: 10,
            children: [
              for (final j in jobs) _JobTile(icon: j.$3, label: j.$2, onTap: () => context.go(j.$1)),
              _JobTile(icon: Icons.support_agent_rounded, label: 'Ask the helper', accent: true, onTap: () => ref.read(assistantOpenProvider.notifier).toggle()),
            ],
          ),
        ],
      ),
      ),
    );
  }
}

/// One everyday job: a big icon and a short name. Easy to hit with a finger and easy to read.
class _JobTile extends StatefulWidget {
  const _JobTile({required this.icon, required this.label, required this.onTap, this.accent = false});

  final IconData icon;
  final String label;
  final VoidCallback onTap;
  final bool accent;

  @override
  State<_JobTile> createState() => _JobTileState();
}

class _JobTileState extends State<_JobTile> {
  bool _hover = false;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return MouseRegion(
      onEnter: (_) => setState(() => _hover = true),
      onExit: (_) => setState(() => _hover = false),
      cursor: SystemMouseCursors.click,
      child: AnimatedContainer(
        duration: AppMotion.fast,
        transform: Matrix4.translationValues(0, _hover ? -3 : 0, 0),
        decoration: BoxDecoration(
          color: _hover ? AppColors.primary.withValues(alpha: 0.12) : c.surfaceHigh,
          borderRadius: BorderRadius.circular(AppRadius.lg),
          border: Border.all(color: _hover ? AppColors.primary.withValues(alpha: 0.55) : c.border),
        ),
        child: Material(
          type: MaterialType.transparency,
          child: InkWell(
            borderRadius: BorderRadius.circular(AppRadius.lg),
            onTap: widget.onTap,
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 14),
              child: Column(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  Container(
                    width: 42,
                    height: 42,
                    decoration: BoxDecoration(
                      gradient: widget.accent ? null : AppColors.brand,
                      color: widget.accent ? c.surface : null,
                      border: widget.accent ? Border.all(color: AppColors.primary.withValues(alpha: 0.6)) : null,
                      borderRadius: BorderRadius.circular(13),
                    ),
                    child: Icon(widget.icon, size: 20, color: widget.accent ? AppColors.primary : Colors.white),
                  ),
                  const SizedBox(height: 10),
                  Text(widget.label, textAlign: TextAlign.center, maxLines: 2, overflow: TextOverflow.ellipsis, style: TextStyle(fontSize: 13, fontWeight: FontWeight.w700, color: c.textPrimary, height: 1.2)),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
