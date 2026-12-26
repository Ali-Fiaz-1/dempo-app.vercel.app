import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/permissions.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import '../auth/auth_controller.dart';
import 'scores_api.dart';
import 'scores_widgets.dart';

/// Part 4.1: efficiency scores (SCOR-01 to SCOR-08). Managers see rankings, the day's scores and goal progress;
/// an employee sees their own score with its breakdown.
class ScoresScreen extends ConsumerWidget {
  const ScoresScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final me = ref.watch(currentUserProvider);
    return me.can(Perm.scoresView) ? const _TeamScores() : const MyScoresView();
  }
}

// ---------------------------------------------------------------- managers, HR, admin

class _TeamScores extends ConsumerStatefulWidget {
  const _TeamScores();

  @override
  ConsumerState<_TeamScores> createState() => _TeamScoresState();
}

class _TeamScoresState extends ConsumerState<_TeamScores> {
  DateTime _date = DateTime.now();
  String _period = 'day';
  int _tab = 0;
  late Future<Rankings> _rankings;
  late Future<List<DailyScore>> _day;
  late Future<List<GoalRow>> _goals;

  @override
  void initState() {
    super.initState();
    _load();
  }

  void _load() {
    final api = ref.read(scoresApiProvider);
    _rankings = api.rankings(_period, _date);
    _day = api.day(_date);
    _goals = api.goals(_date);
  }

  void _reload() => setState(_load);

  Future<void> _pickDate() async {
    final picked = await showDatePicker(context: context, initialDate: _date, firstDate: DateTime(2025), lastDate: DateTime.now());
    if (picked != null) {
      _date = picked;
      _reload();
    }
  }

  String get _periodText => switch (_period) {
        'week' => 'Week of ${DateFormat('d MMM').format(_date.subtract(Duration(days: _date.weekday - 1)))}',
        'month' => DateFormat('MMMM y').format(_date),
        _ => DateFormat('EEE d MMM y').format(_date),
      };

  @override
  Widget build(BuildContext context) {
    return DefaultTabController(
      length: 3,
      initialIndex: _tab,
      child: ListView(
        padding: const EdgeInsets.all(24),
        children: [
          PageHeader(
            title: 'Efficiency scores',
            subtitle: 'Daily 0–100 score from attendance, active time, posture and tasks',
            actions: [
              SegmentedButton<String>(
                segments: const [
                  ButtonSegment(value: 'day', label: Text('Day')),
                  ButtonSegment(value: 'week', label: Text('Week')),
                  ButtonSegment(value: 'month', label: Text('Month')),
                ],
                selected: {_period},
                showSelectedIcon: false,
                onSelectionChanged: (s) {
                  _period = s.first;
                  _reload();
                },
              ),
              OutlinedButton.icon(style: kFilterButton, onPressed: _pickDate, icon: const Icon(Icons.calendar_today_outlined, size: 16), label: Text(_periodText)),
              IconButton(tooltip: 'Refresh', onPressed: _reload, icon: const Icon(Icons.refresh_rounded)),
            ],
          ),
          const SizedBox(height: 16),
          TabBar(
            isScrollable: true,
            tabAlignment: TabAlignment.start,
            onTap: (i) => setState(() => _tab = i),
            tabs: const [Tab(text: 'Rankings'), Tab(text: 'Daily scores'), Tab(text: 'Goal progress')],
          ),
          const SizedBox(height: 16),
          switch (_tab) {
            0 => _future(_rankings, (r) => _RankingsView(data: r)),
            1 => _future(_day, (rows) => _DayView(rows: rows, date: _date)),
            _ => _future(_goals, (rows) => _GoalsView(rows: rows, month: _date)),
          },
        ],
      ),
    );
  }

  Widget _future<T>(Future<T> future, Widget Function(T) child) => FutureBuilder<T>(
        future: future,
        builder: (context, snap) {
          if (snap.hasError) return ErrorView(message: friendlyError(snap.error!), onRetry: _reload);
          if (!snap.hasData) return const Column(children: [SkeletonCards(), SizedBox(height: 16), SkeletonList(rows: 6)]);
          return child(snap.data as T);
        },
      );
}

class _RankingsView extends ConsumerWidget {
  const _RankingsView({required this.data});

  final Rankings data;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    if (data.top.isEmpty || data.topPerformer == null) {
      return const EmptyView(message: 'No scores above 0 for this period yet. Scores grow once people check in on a working day.', icon: Icons.leaderboard_outlined);
    }
    final top = data.topPerformer!;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        _Grid(minWidth: 240, children: [
          StatCard(
            label: 'Top performer',
            value: top.employeeName,
            icon: Icons.emoji_events_outlined,
            color: AppColors.warning,
            caption: '${top.average.toStringAsFixed(1)} · ${top.branchName}',
          ),
          StatCard(
            label: data.branches.length > 1 ? 'Company average' : 'Branch average',
            value: scoreText(data.companyAverage),
            icon: Icons.speed_rounded,
            caption: '${data.bands.values.fold<int>(0, (a, b) => a + b)} employees scored',
          ),
          StatCard(
            label: 'Low performers',
            value: '${data.lowPerformers.length}',
            icon: Icons.trending_down_rounded,
            color: AppColors.danger,
            caption: 'Below ${data.lowPerformerBelow.toStringAsFixed(0)}',
          ),
        ]),
        const SizedBox(height: 16),
        SectionCard(
          title: 'Score bands',
          child: Wrap(
            spacing: 10,
            runSpacing: 10,
            children: [
              for (final b in bandLabels.entries)
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
                  decoration: BoxDecoration(
                    color: bandColor(b.key).withValues(alpha: 0.10),
                    borderRadius: BorderRadius.circular(10),
                    border: Border.all(color: bandColor(b.key).withValues(alpha: 0.35)),
                  ),
                  child: Row(mainAxisSize: MainAxisSize.min, children: [
                    Text('${data.bands[b.key] ?? 0}', style: TextStyle(fontSize: 20, fontWeight: FontWeight.w700, color: bandColor(b.key))),
                    const SizedBox(width: 8),
                    Text(b.value),
                  ]),
                ),
            ],
          ),
        ),
        if (data.branches.length > 1) ...[
          const SizedBox(height: 16),
          SectionCard(
            title: 'Branch scores',
            subtitle: 'Average of the employee scores; leave and holidays are not counted',
            child: Column(children: [
              for (final b in data.branches)
                Padding(
                  padding: const EdgeInsets.symmetric(vertical: 6),
                  child: Row(children: [
                    SizedBox(width: 140, child: Text(b.branchName, style: const TextStyle(fontWeight: FontWeight.w600))),
                    Expanded(
                      child: ClipRRect(
                        borderRadius: BorderRadius.circular(4),
                        child: LinearProgressIndicator(
                          value: (b.average ?? 0) / 100,
                          minHeight: 8,
                          backgroundColor: context.colors.surfaceHigh,
                          color: AppColors.primary,
                        ),
                      ),
                    ),
                    const SizedBox(width: 12),
                    SizedBox(width: 44, child: Text(scoreText(b.average), textAlign: TextAlign.end, style: const TextStyle(fontWeight: FontWeight.w700, fontFeatures: tabularFigures))),
                    SizedBox(width: 90, child: Text('${b.employees} people', textAlign: TextAlign.end, style: TextStyle(color: context.colors.textMuted, fontSize: 12))),
                  ]),
                ),
            ]),
          ),
        ],
        const SizedBox(height: 16),
        _Grid(minWidth: 380, children: [
          SectionCard(title: 'Top 10', child: _RankList(rows: data.top)),
          SectionCard(title: 'Bottom 10', child: _RankList(rows: data.bottom)),
        ]),
        if (data.lowPerformers.isNotEmpty) ...[
          const SizedBox(height: 16),
          SectionCard(
            title: 'Low performers',
            subtitle: 'Average below ${data.lowPerformerBelow.toStringAsFixed(0)} for this period',
            child: _RankList(rows: data.lowPerformers),
          ),
        ],
      ],
    );
  }
}

class _RankList extends ConsumerWidget {
  const _RankList({required this.rows});

  final List<RankRow> rows;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Column(children: [
      for (final r in rows)
        InkWell(
          borderRadius: BorderRadius.circular(8),
          onTap: () => showScoreHistory(context, ref, r.employeeId, r.employeeName),
          child: Padding(
            padding: const EdgeInsets.symmetric(vertical: 7, horizontal: 4),
            child: Row(children: [
              SizedBox(width: 28, child: Text('${r.rank}', style: TextStyle(color: context.colors.textMuted, fontFeatures: tabularFigures))),
              AppAvatar(name: r.employeeName, url: r.photoUrl, size: 30),
              const SizedBox(width: 10),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(r.employeeName, style: const TextStyle(fontWeight: FontWeight.w600), overflow: TextOverflow.ellipsis),
                  Text('${r.branchName} · ${r.days} ${r.days == 1 ? 'day' : 'days'}', style: TextStyle(color: context.colors.textMuted, fontSize: 12)),
                ]),
              ),
              Text(r.average.toStringAsFixed(1), style: TextStyle(fontWeight: FontWeight.w700, color: bandColor(r.band), fontFeatures: tabularFigures)),
            ]),
          ),
        ),
    ]);
  }
}

class _DayView extends ConsumerWidget {
  const _DayView({required this.rows, required this.date});

  final List<DailyScore> rows;
  final DateTime date;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    if (rows.isEmpty) return const EmptyView(message: 'No scores on this day. Weekly offs, holidays and leave are not scored.');
    final muted = TextStyle(color: context.colors.textMuted, fontSize: 12);
    return SectionCard(
      title: 'Scores on ${DateFormat('EEE d MMM y').format(date)}',
      subtitle: 'Tap a row for the breakdown',
      child: Column(children: [
        for (final s in rows)
          InkWell(
            onTap: () => showScoreDialog(context, s),
            borderRadius: BorderRadius.circular(8),
            child: Padding(
              padding: const EdgeInsets.symmetric(vertical: 8, horizontal: 4),
              child: Row(children: [
                Expanded(
                  flex: 3,
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text(s.employeeName, style: const TextStyle(fontWeight: FontWeight.w600)),
                    Text('${s.employeeCode} · ${s.branchName}', style: muted),
                  ]),
                ),
                for (final c in s.components)
                  Expanded(
                    child: Tooltip(
                      message: c.label,
                      child: Text(c.included ? scoreText(c.value) : '—', textAlign: TextAlign.center, style: const TextStyle(fontFeatures: tabularFigures)),
                    ),
                  ),
                Expanded(
                  flex: 2,
                  child: Align(alignment: Alignment.centerRight, child: ScoreNumber(score: s.score, band: s.band, size: 16)),
                ),
              ]),
            ),
          ),
      ]),
    );
  }
}

class _GoalsView extends StatelessWidget {
  const _GoalsView({required this.rows, required this.month});

  final List<GoalRow> rows;
  final DateTime month;

  @override
  Widget build(BuildContext context) {
    if (rows.isEmpty) return const EmptyView(message: 'No employees for you to see.');
    final onTrack = rows.where((r) => r.onTrack).length;
    return SectionCard(
      title: 'Goal progress · ${DateFormat('MMMM y').format(month)}',
      subtitle: 'Monthly average against the goal of ${rows.first.goal.toStringAsFixed(0)} · $onTrack of ${rows.length} on track',
      child: Column(children: [
        for (final g in rows)
          Padding(
            padding: const EdgeInsets.symmetric(vertical: 8),
            child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
              SizedBox(
                width: 200,
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(g.employeeName, style: const TextStyle(fontWeight: FontWeight.w600)),
                  Text(g.branchName, style: TextStyle(color: context.colors.textMuted, fontSize: 12)),
                ]),
              ),
              Expanded(child: GoalBar(goal: g)),
            ]),
          ),
      ]),
    );
  }
}

// ---------------------------------------------------------------- an employee's own scores

final myScoresProvider = FutureProvider.autoDispose<List<DailyScore>>((ref) => ref.watch(scoresApiProvider).mine());
final myGoalProvider = FutureProvider.autoDispose<GoalRow>((ref) => ref.watch(scoresApiProvider).myGoal());

class MyScoresView extends ConsumerWidget {
  const MyScoresView({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final scores = ref.watch(myScoresProvider);
    final goal = ref.watch(myGoalProvider);
    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        PageHeader(
          title: 'My score',
          subtitle: 'Your daily score and how it was worked out',
          actions: [
            IconButton(
              tooltip: 'Refresh',
              onPressed: () {
                ref.invalidate(myScoresProvider);
                ref.invalidate(myGoalProvider);
              },
              icon: const Icon(Icons.refresh_rounded),
            ),
          ],
        ),
        const SizedBox(height: 16),
        scores.when(
          loading: () => const SkeletonList(rows: 6),
          error: (e, _) => ErrorView(message: friendlyError(e), onRetry: () => ref.invalidate(myScoresProvider)),
          data: (rows) {
            if (rows.isEmpty) return const EmptyView(message: 'No scores yet. Your score starts when your shift starts on a working day.');
            final latest = rows.last;
            final history = rows.reversed.toList();
            final avg = rows.fold<double>(0, (a, s) => a + s.score) / rows.length;
            return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              _Grid(minWidth: 380, children: [
                SectionCard(
                  title: DateUtils.isSameDay(latest.workDate, DateTime.now()) ? 'Today' : DateFormat('EEE d MMM').format(latest.workDate),
                  child: ScoreBreakdown(score: latest),
                ),
                Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                  SectionCard(
                    title: 'Goal this month',
                    child: goal.when(
                      loading: () => const LinearProgressIndicator(),
                      error: (e, _) => Text(friendlyError(e)),
                      data: (g) => GoalBar(goal: g),
                    ),
                  ),
                  const SizedBox(height: 16),
                  StatCard(label: 'Average, last 30 days', value: avg.toStringAsFixed(1), icon: Icons.speed_rounded, caption: '${rows.length} scored days'),
                ]),
              ]),
              const SizedBox(height: 16),
              SectionCard(title: 'Last 30 days', subtitle: 'Tap a day for its breakdown', child: ScoreHistoryList(scores: history, shrinkWrap: true)),
            ]);
          },
        ),
      ],
    );
  }
}

class _Grid extends StatelessWidget {
  const _Grid({required this.children, required this.minWidth});

  final List<Widget> children;
  final double minWidth;

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(builder: (context, c) {
      const gap = 16.0;
      final columns = (c.maxWidth / minWidth).floor().clamp(1, children.length);
      final width = (c.maxWidth - gap * (columns - 1)) / columns;
      return Wrap(spacing: gap, runSpacing: gap, crossAxisAlignment: WrapCrossAlignment.start, children: [
        for (final child in children) SizedBox(width: width, child: child),
      ]);
    });
  }
}
