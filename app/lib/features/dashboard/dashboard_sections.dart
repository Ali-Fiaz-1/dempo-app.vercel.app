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
import '../scores/scores_api.dart';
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
  const TodaySection({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final data = ref.watch(hrDashboardProvider);
    final c = context.colors;
    return data.when(
      loading: () => const SkeletonList(rows: 3),
      error: (e, _) => ErrorView(message: friendlyError(e), onRetry: () => ref.invalidate(hrDashboardProvider)),
      data: (d) => Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          CardGrid(
            children: [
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
                    title: 'Task Progress',
                    trailing: TextButton(onPressed: () => context.go('/tasks'), child: const Text('Open board')),
                    child: d.upcoming.isEmpty
                        ? Padding(padding: const EdgeInsets.all(8), child: Text('No open tasks.', style: TextStyle(color: c.textMuted)))
                        : Column(
                            children: [
                              for (final t in d.upcoming) _TaskBar(task: t),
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
                title: 'Recent Announcements',
                trailing: TextButton(onPressed: () => context.go('/announcements'), child: const Text('See all')),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    for (final (n, a) in d.news.take(3).indexed) ...[
                      if (n > 0) const Divider(height: 1),
                      Padding(
                        padding: const EdgeInsets.symmetric(vertical: 10),
                        child: Row(
                          children: [
                            CircleAvatar(radius: 18, backgroundColor: AppColors.primary.withValues(alpha: 0.14), child: const Icon(Icons.campaign_outlined, size: 18, color: AppColors.primary)),
                            const SizedBox(width: 12),
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(a.title, style: const TextStyle(fontWeight: FontWeight.w600)),
                                  Text(a.body, maxLines: 1, overflow: TextOverflow.ellipsis, style: TextStyle(color: c.textSecondary, fontSize: 13)),
                                ],
                              ),
                            ),
                          ],
                        ),
                      ),
                    ],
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

/// One task in "Task Progress": name, state and a bar showing how far along it is.
class _TaskBar extends StatelessWidget {
  const _TaskBar({required this.task});

  final Task task;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final (label, share, color) = switch (task.status) {
      'done' => ('Completed', 1.0, AppColors.accent),
      'review' => ('In Review', 0.8, AppColors.purple),
      'in_progress' => ('In Progress', 0.5, AppColors.primary),
      _ => ('To Do', 0.05, c.textMuted),
    };
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 8),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              Expanded(child: Text(task.title, overflow: TextOverflow.ellipsis, style: const TextStyle(fontWeight: FontWeight.w600))),
              const SizedBox(width: 10),
              Text(label, style: TextStyle(color: color, fontWeight: FontWeight.w600, fontSize: 13)),
            ],
          ),
          Text('Due ${DateFormat('d MMM, h:mm a').format(task.dueAt)}', style: TextStyle(fontSize: 11.5, color: task.overdue ? AppColors.danger : c.textMuted)),
          const SizedBox(height: 6),
          ClipRRect(borderRadius: BorderRadius.circular(3), child: LinearProgressIndicator(value: share, minHeight: 4, color: color, backgroundColor: c.border)),
        ],
      ),
    );
  }
}

final _myFiguresProvider = FutureProvider.autoDispose<(double?, double?)>((ref) async {
  final api = ref.watch(scoresApiProvider);
  final now = DateTime.now();
  double? mean(List<DailyScore> s) => s.isEmpty ? null : s.map((x) => x.score).reduce((a, b) => a + b) / s.length;
  final recent = await api.mine(start: now.subtract(const Duration(days: 29)), end: now);
  final before = await api.mine(start: now.subtract(const Duration(days: 59)), end: now.subtract(const Duration(days: 30)));
  return (mean(recent), mean(before));
});

/// The four Figma cards of the employee dashboard.
class MyFigures extends ConsumerWidget {
  const MyFigures({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final scores = ref.watch(_myFiguresProvider).value;
    final mine = ref.watch(myDashboardProvider).value;
    final recent = scores?.$1, before = scores?.$2;
    final totals = mine?.totals ?? const <String, int>{};
    final came = (totals['present'] ?? 0) + (totals['late'] ?? 0);
    final days = came + (totals['absent'] ?? 0);
    final diff = recent == null || before == null || (recent - before).abs() < 0.05 ? null : recent - before;
    return CardGrid(children: [
      FigureCard(
        label: 'My Efficiency',
        value: recent == null ? '—' : '${recent.round()}%',
        valueColor: AppColors.accent,
        caption: diff == null ? 'last 30 days' : '${diff.abs().toStringAsFixed(1)} points ${diff >= 0 ? 'up' : 'down'}',
        captionColor: diff == null ? null : (diff >= 0 ? AppColors.accent : AppColors.danger),
        onTap: () => context.go('/scores'),
      ),
      FigureCard(label: 'My Attendance', value: days == 0 ? '—' : '${(100 * came / days).round()}%', caption: 'this month', onTap: () => context.go('/attendance')),
      FigureCard(label: 'My Tasks', value: mine == null ? '—' : '${mine.taskStats['completed'] ?? 0}/${mine.taskStats['total'] ?? 0}', caption: 'done', onTap: () => context.go('/tasks')),
      FigureCard(label: 'Past Performance', value: before == null ? '—' : '${before.round()}%', valueColor: AppColors.accent, caption: 'the 30 days before', onTap: () => context.go('/scores')),
    ]);
  }
}
