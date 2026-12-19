import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:intl/intl.dart';

import '../../core/api_client.dart';
import '../../core/providers.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import '../attendance/attendance_api.dart';
import '../attendance/attendance_screen.dart' show dayColor, dayLabel;
import '../leave/leave_api.dart';
import '../announcements/announcements_screen.dart';
import '../tasks/tasks_api.dart';

class HrDashboardData {
  HrDashboardData.fromJson(Map<String, dynamic> j)
      : headcount = (j['headcount'] as Map).map((k, v) => MapEntry(k as String, v as int)),
        today = (j['today'] as Map).map((k, v) => MapEntry(k as String, v as int)),
        pendingLeave = j['pending_leave_requests'] as int,
        late = (j['late_arrivals'] as List).map((e) => DailyRow.fromJson(e as Map<String, dynamic>)).toList();

  final Map<String, int> headcount;
  final Map<String, int> today;
  final int pendingLeave;
  final List<DailyRow> late;
}

final hrDashboardProvider = FutureProvider.autoDispose<HrDashboardData>((ref) async {
  final d = await ref.watch(apiClientProvider).get('/dashboard/hr') as Map<String, dynamic>;
  return HrDashboardData.fromJson(d);
});

class MyDashboardData {
  MyDashboardData.fromJson(Map<String, dynamic> j)
      : status = (j['today'] as Map)['status'] as String,
        checkIn = (j['today'] as Map)['check_in_local'] as String?,
        totals = (j['attendance_totals'] as Map).map((k, v) => MapEntry(k as String, v as int)),
        taskStats = j['tasks'] as Map<String, dynamic>,
        upcoming = (j['upcoming_tasks'] as List).map((e) => Task.fromJson(e as Map<String, dynamic>)).toList(),
        balances = (j['leave_balances'] as List).map((e) => LeaveBalance.fromJson(e as Map<String, dynamic>)).toList(),
        news = (j['announcements'] as List).map((e) => Announcement.fromJson(e as Map<String, dynamic>)).toList(),
        unread = j['unread_notifications'] as int;

  final String status;
  final String? checkIn;
  final Map<String, int> totals;
  final Map<String, dynamic> taskStats;
  final List<Task> upcoming;
  final List<LeaveBalance> balances;
  final List<Announcement> news;
  final int unread;
}

final myDashboardProvider = FutureProvider.autoDispose<MyDashboardData>((ref) async {
  final d = await ref.watch(apiClientProvider).get('/dashboard/me') as Map<String, dynamic>;
  return MyDashboardData.fromJson(d);
});

/// Today's attendance, pending leave and late arrivals for HR and managers (DASH-03).
class TodaySection extends ConsumerWidget {
  const TodaySection({super.key, this.leading = const []});

  /// Company cards shown first, in the same grid as today's numbers, so the whole block lines up.
  final List<Widget> leading;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final data = ref.watch(hrDashboardProvider);
    final c = context.colors;
    return data.when(
      loading: () => Column(children: [CardGrid(children: leading), const SizedBox(height: 16), const SkeletonList(rows: 3)]),
      error: (e, _) => Column(children: [CardGrid(children: leading), const SizedBox(height: 16), ErrorView(message: friendlyError(e), onRetry: () => ref.invalidate(hrDashboardProvider))]),
      data: (d) => Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          CardGrid(
            children: [
              ...leading,
              _tile(context, 'Present today', '${(d.today['present'] ?? 0) + (d.today['late'] ?? 0)}', Icons.how_to_reg_outlined, AppColors.accent, () => context.go('/attendance')),
              _tile(context, 'Late', '${d.today['late'] ?? 0}', Icons.schedule, AppColors.warning, () => context.go('/attendance')),
              _tile(context, 'Absent or not marked', '${(d.today['absent'] ?? 0) + (d.today['not_marked'] ?? 0)}', Icons.person_off_outlined, AppColors.danger, () => context.go('/attendance')),
              _tile(context, 'On leave', '${d.today['leave'] ?? 0}', Icons.beach_access_outlined, AppColors.info, () => context.go('/leave')),
              _tile(context, 'Leave to approve', '${d.pendingLeave}', Icons.inbox_outlined, AppColors.purple, () => context.go('/leave')),
            ],
          ),
          const SizedBox(height: 20),
          SectionCard(
            title: 'Late arrivals today',
            trailing: TextButton(onPressed: () => context.go('/attendance'), child: const Text('Open attendance')),
            child: d.late.isEmpty
                ? Padding(padding: const EdgeInsets.all(8), child: Text('Nobody is late so far.', style: TextStyle(color: c.textMuted)))
                : Column(
                    children: [
                      for (final r in d.late.take(8))
                        Padding(
                          padding: const EdgeInsets.symmetric(vertical: 6),
                          child: Row(
                            children: [
                              AppAvatar(name: r.name, size: 28),
                              const SizedBox(width: 10),
                              Expanded(child: Text(r.name, overflow: TextOverflow.ellipsis)),
                              Text(r.branchName, style: TextStyle(color: c.textMuted, fontSize: 12)),
                              const SizedBox(width: 12),
                              AppBadge('${minutesText(r.lateMinutes)} late', color: AppColors.warning, dot: false),
                            ],
                          ),
                        ),
                    ],
                  ),
          ),
        ],
      ),
    );
  }

  Widget _tile(BuildContext context, String label, String value, IconData icon, Color color, VoidCallback onTap) =>
      StatCard(label: label, value: value, icon: icon, color: color, onTap: onTap);
}

/// The employee's own dashboard (DASH-02): my day, tasks, leave and news.
class MyDaySection extends ConsumerWidget {
  const MyDaySection({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final data = ref.watch(myDashboardProvider);
    final c = context.colors;
    return data.when(
      loading: () => const Column(children: [SkeletonCards(), SizedBox(height: 20), SkeletonList(rows: 4)]),
      error: (e, _) => ErrorView(message: friendlyError(e), onRetry: () => ref.invalidate(myDashboardProvider)),
      data: (d) {
        final open = (d.taskStats['total'] as int? ?? 0) - (d.taskStats['completed'] as int? ?? 0);
        final onTimePct = d.taskStats['on_time_pct'];
        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            CardGrid(
              children: [
                SizedBox(
                  child: StatCard(
                    label: 'Today',
                    value: dayLabel(d.status),
                    icon: Icons.event_available_outlined,
                    color: dayColor(d.status),
                    caption: d.checkIn == null ? 'Not checked in' : 'In at ${t12(d.checkIn)}',
                    onTap: () => context.go('/attendance'),
                  ),
                ),
                SizedBox(child: StatCard(label: 'Open tasks', value: '$open', icon: Icons.task_alt_rounded, color: AppColors.warning, caption: '${d.taskStats['overdue'] ?? 0} overdue', onTap: () => context.go('/tasks'))),
                SizedBox(
                  child: StatCard(label: 'Tasks on time', value: onTimePct == null ? '—' : '${(onTimePct as num).round()}%', icon: Icons.timer_outlined, color: AppColors.accent, caption: '${d.taskStats['completed'] ?? 0} completed'),
                ),
                SizedBox(child: StatCard(label: 'Unread', value: '${d.unread}', icon: Icons.notifications_none_rounded, color: AppColors.info, onTap: () => context.go('/notifications'))),
              ],
            ),
            const SizedBox(height: 20),
            CardGrid(
              minTileWidth: 340,
              maxColumns: 2,
              children: [
                SizedBox(
                  child: SectionCard(
                    title: 'Coming up',
                    trailing: TextButton(onPressed: () => context.go('/tasks'), child: const Text('Open board')),
                    child: d.upcoming.isEmpty
                        ? Padding(padding: const EdgeInsets.all(8), child: Text('No open tasks.', style: TextStyle(color: c.textMuted)))
                        : Column(
                            children: [
                              for (final t in d.upcoming)
                                Padding(
                                  padding: const EdgeInsets.symmetric(vertical: 6),
                                  child: Row(
                                    children: [
                                      Expanded(child: Text(t.title, overflow: TextOverflow.ellipsis)),
                                      Text(DateFormat('d MMM, h:mm a').format(t.dueAt), style: TextStyle(fontSize: 12, color: t.overdue ? AppColors.danger : c.textMuted)),
                                    ],
                                  ),
                                ),
                            ],
                          ),
                  ),
                ),
                SizedBox(
                  child: SectionCard(
                    title: 'Leave left',
                    trailing: TextButton(onPressed: () => context.go('/leave'), child: const Text('Request leave')),
                    child: Column(
                      children: [
                        for (final b in d.balances)
                          Padding(
                            padding: const EdgeInsets.symmetric(vertical: 6),
                            child: Row(
                              children: [
                                Expanded(child: Text(leaveTypeLabel(b.type))),
                                Text('${b.remaining} of ${b.quota} days', style: TextStyle(color: c.textSecondary, fontFeatures: tabularFigures)),
                              ],
                            ),
                          ),
                      ],
                    ),
                  ),
                ),
              ],
            ),
            if (d.news.isNotEmpty) ...[
              const SizedBox(height: 16),
              SectionCard(
                title: 'Latest announcements',
                trailing: TextButton(onPressed: () => context.go('/announcements'), child: const Text('See all')),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    for (final a in d.news.take(3))
                      Padding(
                        padding: const EdgeInsets.symmetric(vertical: 6),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(a.title, style: const TextStyle(fontWeight: FontWeight.w600)),
                            Text(a.body, maxLines: 2, overflow: TextOverflow.ellipsis, style: TextStyle(color: c.textSecondary, fontSize: 13)),
                          ],
                        ),
                      ),
                  ],
                ),
              ),
            ],
          ],
        );
      },
    );
  }
}
