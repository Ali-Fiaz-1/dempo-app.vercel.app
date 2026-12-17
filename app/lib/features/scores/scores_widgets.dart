import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import 'scores_api.dart';

/// The score as a big number with its band.
class ScoreNumber extends StatelessWidget {
  const ScoreNumber({super.key, required this.score, required this.band, this.size = 40});

  final double score;
  final String band;
  final double size;

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      crossAxisAlignment: CrossAxisAlignment.center,
      children: [
        Text(score.toStringAsFixed(1),
            style: TextStyle(fontSize: size, fontWeight: FontWeight.w700, color: bandColor(band), fontFeatures: tabularFigures)),
        const SizedBox(width: 10),
        AppBadge(bandLabels[band] ?? band, color: bandColor(band)),
      ],
    );
  }
}

/// SCOR-04: each component's value, weight and points, the reasons and the camera coverage.
class ScoreBreakdown extends StatelessWidget {
  const ScoreBreakdown({super.key, required this.score});

  final DailyScore score;

  @override
  Widget build(BuildContext context) {
    final muted = TextStyle(color: context.colors.textMuted, fontSize: 12);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      mainAxisSize: MainAxisSize.min,
      children: [
        Wrap(
          spacing: 12,
          runSpacing: 8,
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            ScoreNumber(score: score.score, band: score.band),
            AppBadge(score.isFinal ? 'Final' : 'Live, updates every minute', color: score.isFinal ? AppColors.purple : AppColors.info),
            Text('Camera coverage ${score.cameraCoverage.toStringAsFixed(0)}%', style: muted),
          ],
        ),
        const SizedBox(height: 16),
        Table(
          columnWidths: const {0: FlexColumnWidth(2.2), 1: FlexColumnWidth(1), 2: FlexColumnWidth(1), 3: FlexColumnWidth(1)},
          defaultVerticalAlignment: TableCellVerticalAlignment.middle,
          children: [
            TableRow(children: [
              for (final h in ['Part', 'Value', 'Weight', 'Points'])
                Padding(padding: const EdgeInsets.only(bottom: 8), child: Text(h, style: muted.copyWith(fontWeight: FontWeight.w600))),
            ]),
            for (final c in score.components)
              TableRow(children: [
                Padding(
                  padding: const EdgeInsets.symmetric(vertical: 6),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(c.label, style: const TextStyle(fontWeight: FontWeight.w600)),
                      const SizedBox(height: 4),
                      ClipRRect(
                        borderRadius: BorderRadius.circular(4),
                        child: LinearProgressIndicator(
                          value: (c.value ?? 0) / 100,
                          minHeight: 5,
                          backgroundColor: context.colors.surfaceHigh,
                          color: c.included ? AppColors.primary : context.colors.border,
                        ),
                      ),
                    ],
                  ),
                ),
                Padding(
                  padding: const EdgeInsets.only(left: 12),
                  child: Text(c.included ? scoreText(c.value) : 'Left out', style: TextStyle(fontFeatures: tabularFigures, color: c.included ? null : context.colors.textMuted)),
                ),
                Text(c.included ? '${c.weight}%' : '—', style: const TextStyle(fontFeatures: tabularFigures)),
                Text(c.included ? c.points.toStringAsFixed(1) : '—', style: const TextStyle(fontFeatures: tabularFigures, fontWeight: FontWeight.w600)),
              ]),
            TableRow(children: [
              Padding(padding: const EdgeInsets.only(top: 8), child: Text('Score', style: TextStyle(fontWeight: FontWeight.w700, color: context.colors.textPrimary))),
              const SizedBox(),
              const SizedBox(),
              Padding(
                padding: const EdgeInsets.only(top: 8),
                child: Text(score.score.toStringAsFixed(1), style: const TextStyle(fontWeight: FontWeight.w700, fontFeatures: tabularFigures)),
              ),
            ]),
          ],
        ),
        if (score.components.any((c) => !c.included)) ...[
          const SizedBox(height: 8),
          Text('A part that is left out does not lower the score: the other weights are re-balanced.', style: muted),
        ],
        if (score.reasons.isNotEmpty) ...[
          const SizedBox(height: 14),
          Text('Why', style: muted.copyWith(fontWeight: FontWeight.w600)),
          const SizedBox(height: 6),
          Wrap(
            spacing: 6,
            runSpacing: 6,
            children: [
              for (final r in score.reasons)
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                  decoration: BoxDecoration(color: context.colors.surfaceHigh, borderRadius: BorderRadius.circular(20)),
                  child: Text(r, style: const TextStyle(fontSize: 12)),
                ),
            ],
          ),
        ],
      ],
    );
  }
}

Future<void> showScoreDialog(BuildContext context, DailyScore score) {
  return showDialog<void>(
    context: context,
    builder: (context) => AlertDialog(
      title: Text('${score.employeeName} · ${DateFormat('EEE d MMM y').format(score.workDate)}'),
      content: SizedBox(width: 520, child: SingleChildScrollView(child: ScoreBreakdown(score: score))),
      actions: [TextButton(onPressed: () => Navigator.pop(context), child: const Text('Close'))],
    ),
  );
}

/// The last 30 days of one employee; a tap shows the day's breakdown.
Future<void> showScoreHistory(BuildContext context, WidgetRef ref, String employeeId, String name) {
  final future = ref.read(scoresApiProvider).employee(employeeId);
  return showDialog<void>(
    context: context,
    builder: (context) => AlertDialog(
      title: Text('$name · last 30 days'),
      content: SizedBox(
        width: 520,
        height: 460,
        child: FutureBuilder<List<DailyScore>>(
          future: future,
          builder: (context, snap) {
            if (snap.hasError) return ErrorView(message: friendlyError(snap.error!));
            if (!snap.hasData) return const Center(child: CircularProgressIndicator());
            final rows = snap.data!.reversed.toList();
            if (rows.isEmpty) return const EmptyView(message: 'No scored working days yet.');
            return ScoreHistoryList(scores: rows);
          },
        ),
      ),
      actions: [TextButton(onPressed: () => Navigator.pop(context), child: const Text('Close'))],
    ),
  );
}

/// Days newest first, with a small bar for each score.
class ScoreHistoryList extends StatelessWidget {
  const ScoreHistoryList({super.key, required this.scores, this.shrinkWrap = false});

  final List<DailyScore> scores;
  final bool shrinkWrap;

  @override
  Widget build(BuildContext context) {
    return ListView.separated(
      shrinkWrap: shrinkWrap,
      physics: shrinkWrap ? const NeverScrollableScrollPhysics() : null,
      itemCount: scores.length,
      separatorBuilder: (_, _) => Divider(height: 1, color: context.colors.border),
      itemBuilder: (context, i) {
        final s = scores[i];
        return ListTile(
          dense: true,
          onTap: () => showScoreDialog(context, s),
          title: Text(DateFormat('EEE d MMM').format(s.workDate)),
          subtitle: Text(s.reasons.take(3).join(' · '), maxLines: 1, overflow: TextOverflow.ellipsis),
          trailing: SizedBox(
            width: 170,
            child: Row(
              children: [
                Expanded(
                  child: ClipRRect(
                    borderRadius: BorderRadius.circular(4),
                    child: LinearProgressIndicator(value: s.score / 100, minHeight: 6, color: bandColor(s.band), backgroundColor: context.colors.surfaceHigh),
                  ),
                ),
                const SizedBox(width: 10),
                SizedBox(
                  width: 40,
                  child: Text(s.score.toStringAsFixed(1), textAlign: TextAlign.end, style: TextStyle(fontWeight: FontWeight.w700, color: bandColor(s.band), fontFeatures: tabularFigures)),
                ),
              ],
            ),
          ),
        );
      },
    );
  }
}

/// Goal progress as a bar: average against the goal.
class GoalBar extends StatelessWidget {
  const GoalBar({super.key, required this.goal});

  final GoalRow goal;

  @override
  Widget build(BuildContext context) {
    final color = goal.onTrack ? AppColors.accent : (goal.progress >= 85 ? AppColors.warning : AppColors.danger);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      mainAxisSize: MainAxisSize.min,
      children: [
        Row(
          children: [
            Expanded(
              child: ClipRRect(
                borderRadius: BorderRadius.circular(6),
                child: LinearProgressIndicator(value: goal.progress / 100, minHeight: 10, color: color, backgroundColor: context.colors.surfaceHigh),
              ),
            ),
            const SizedBox(width: 12),
            Text('${goal.progress.toStringAsFixed(0)}%', style: TextStyle(fontWeight: FontWeight.w700, color: color, fontFeatures: tabularFigures)),
          ],
        ),
        const SizedBox(height: 6),
        Text(
          goal.average == null
              ? 'No scored days yet this month. Goal: ${goal.goal.toStringAsFixed(0)}'
              : 'Average ${goal.average!.toStringAsFixed(1)} of goal ${goal.goal.toStringAsFixed(0)} · '
                  '${goal.daysAtGoal} of ${goal.daysScored} days at goal',
          style: TextStyle(color: context.colors.textSecondary, fontSize: 12),
        ),
      ],
    );
  }
}

final _todayRankingsProvider = FutureProvider.autoDispose<Rankings>((ref) => ref.watch(scoresApiProvider).rankings('day', DateTime.now()));
final _myTodayProvider = FutureProvider.autoDispose<(List<DailyScore>, GoalRow)>((ref) async {
  final api = ref.watch(scoresApiProvider);
  final now = DateTime.now();
  return (await api.mine(start: now, end: now), await api.myGoal());
});

/// Dashboard card (SCOR-07): today's top performer, average, bands and low performers.
class TeamScoreCard extends ConsumerWidget {
  const TeamScoreCard({super.key, required this.onOpen});

  final VoidCallback onOpen;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final data = ref.watch(_todayRankingsProvider);
    return SectionCard(
      title: "Today's efficiency",
      trailing: TextButton(onPressed: onOpen, child: const Text('All scores')),
      child: data.when(
        loading: () => const LinearProgressIndicator(),
        error: (e, _) => Text(friendlyError(e)),
        data: (r) {
          if (r.topPerformer == null) {
            return Text('No scores yet today. They start when the shift starts.', style: TextStyle(color: context.colors.textSecondary));
          }
          final top = r.topPerformer!;
          return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Wrap(spacing: 24, runSpacing: 12, children: [
              _Figure(label: 'Average', value: scoreText(r.companyAverage)),
              _Figure(label: 'Top performer', value: '${top.employeeName} · ${top.average.toStringAsFixed(1)}'),
              _Figure(label: 'Low performers', value: '${r.lowPerformers.length}'),
            ]),
            const SizedBox(height: 14),
            Wrap(spacing: 8, runSpacing: 8, children: [
              for (final b in bandLabels.entries) AppBadge('${b.value} ${r.bands[b.key] ?? 0}', color: bandColor(b.key)),
            ]),
            if (r.lowPerformers.isNotEmpty) ...[
              const SizedBox(height: 12),
              Text('Below ${r.lowPerformerBelow.toStringAsFixed(0)}: ${r.lowPerformers.take(5).map((x) => x.employeeName).join(', ')}'
                  '${r.lowPerformers.length > 5 ? ' and ${r.lowPerformers.length - 5} more' : ''}',
                  style: TextStyle(color: context.colors.textSecondary, fontSize: 12)),
            ],
          ]);
        },
      ),
    );
  }
}

/// Dashboard card for an employee: today's live score and the month's goal.
class MyScoreCard extends ConsumerWidget {
  const MyScoreCard({super.key, required this.onOpen});

  final VoidCallback onOpen;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final data = ref.watch(_myTodayProvider);
    return SectionCard(
      title: 'My score today',
      trailing: TextButton(onPressed: onOpen, child: const Text('Details')),
      child: data.when(
        loading: () => const LinearProgressIndicator(),
        error: (e, _) => Text(friendlyError(e)),
        data: (d) {
          final (today, goal) = d;
          return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            if (today.isEmpty)
              Text('No score yet today.', style: TextStyle(color: context.colors.textSecondary))
            else ...[
              ScoreNumber(score: today.first.score, band: today.first.band, size: 32),
              const SizedBox(height: 6),
              Text(today.first.reasons.take(3).join(' · '), style: TextStyle(color: context.colors.textSecondary, fontSize: 12)),
            ],
            const SizedBox(height: 14),
            GoalBar(goal: goal),
          ]);
        },
      ),
    );
  }
}

class _Figure extends StatelessWidget {
  const _Figure({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) => Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text(label, style: TextStyle(color: context.colors.textMuted, fontSize: 12)),
        const SizedBox(height: 2),
        Text(value, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 16)),
      ]);
}
