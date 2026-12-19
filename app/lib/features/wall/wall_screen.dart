import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/permissions.dart';
import '../../core/theme.dart';
import '../alerts/alerts_api.dart';
import '../auth/auth_controller.dart';
import '../monitoring/live_api.dart';
import '../scores/scores_api.dart';

/// Everything the wall display shows, fetched together every 10 seconds (DASH-04).
class WallData {
  WallData({required this.totals, required this.rankings, required this.alerts, required this.at});

  final Map<String, int> totals;
  final Rankings? rankings;
  final AlertSummary? alerts;
  final DateTime at;
}

final wallDataProvider = FutureProvider.autoDispose<WallData>((ref) async {
  final me = ref.read(currentUserProvider);
  final live = await ref.read(liveApiProvider).status();
  Rankings? rankings;
  AlertSummary? alerts;
  if (me.can(Perm.scoresView)) {
    try {
      rankings = await ref.read(scoresApiProvider).rankings('day', DateTime.now());
    } catch (_) {}
  }
  if (me.can(Perm.alertsView)) {
    try {
      alerts = await ref.read(alertsApiProvider).summary();
    } catch (_) {}
  }
  return WallData(totals: live.totals, rankings: rankings, alerts: alerts, at: DateTime.now());
});

const _wallStates = [
  ('working', 'Working', AppColors.accent),
  ('idle', 'Short break', AppColors.warning),
  ('inactive', 'No activity', AppColors.danger),
  ('absent', 'Absent', Color(0xFF8B93A7)),
  ('on_leave', 'On leave', AppColors.info),
];

/// Part 4.4: wall display. A full-screen dashboard for a TV or monitor in the office: today's status counts, the day's top
/// performers, who needs attention and the open alerts. It refreshes every 10 seconds and rotates the lists every 15 seconds.
class WallScreen extends ConsumerStatefulWidget {
  const WallScreen({super.key});

  @override
  ConsumerState<WallScreen> createState() => _WallScreenState();
}

class _WallScreenState extends ConsumerState<WallScreen> {
  Timer? _refresh;
  Timer? _rotate;
  Timer? _clock;
  int _page = 0;
  DateTime _now = DateTime.now();

  @override
  void initState() {
    super.initState();
    _refresh = Timer.periodic(const Duration(seconds: 10), (_) {
      if (!ref.read(wallDataProvider).isLoading) ref.invalidate(wallDataProvider); // a slow answer is waited for, not restarted
    });
    _rotate = Timer.periodic(const Duration(seconds: 15), (_) => setState(() => _page++));
    _clock = Timer.periodic(const Duration(seconds: 1), (_) => setState(() => _now = DateTime.now()));
  }

  @override
  void dispose() {
    _refresh?.cancel();
    _rotate?.cancel();
    _clock?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final data = ref.watch(wallDataProvider);
    return Scaffold(
      backgroundColor: c.background,
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(28),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Row(children: [
              const Icon(Icons.insights_rounded, color: AppColors.primary, size: 30),
              const SizedBox(width: 12),
              const Text('DEMPO', style: TextStyle(fontSize: 26, fontWeight: FontWeight.w700)),
              const Spacer(),
              Column(crossAxisAlignment: CrossAxisAlignment.end, children: [
                Text(DateFormat('h:mm:ss a').format(_now), style: const TextStyle(fontSize: 30, fontWeight: FontWeight.w700, fontFeatures: [FontFeature.tabularFigures()])),
                Text(DateFormat('EEEE, d MMMM y').format(_now), style: TextStyle(color: c.textMuted)),
              ]),
              const SizedBox(width: 16),
              IconButton(tooltip: 'Close the office TV', onPressed: () => context.go('/dashboard'), icon: const Icon(Icons.close_rounded)),
            ]),
            const SizedBox(height: 22),
            Expanded(
              child: data.when(
                loading: () => data.hasValue ? _body(data.requireValue) : const Center(child: CircularProgressIndicator()),
                error: (e, _) => data.hasValue
                    ? _body(data.requireValue)
                    : Center(child: Text(friendlyError(e), style: TextStyle(color: c.textMuted, fontSize: 20))),
                data: _body,
              ),
            ),
          ]),
        ),
      ),
    );
  }

  Widget _body(WallData d) {
    final c = context.colors;
    final panels = <(String, Widget)>[
      if (d.rankings != null) ('Top performers today', _rankList(d.rankings!.top.take(6).toList(), good: true)),
      if (d.rankings != null && d.rankings!.lowPerformers.isNotEmpty)
        ('Needs attention today (below ${d.rankings!.lowPerformerBelow.toStringAsFixed(0)})', _rankList(d.rankings!.lowPerformers.take(6).toList(), good: false)),
      if (d.alerts != null) ('Open alerts', _alertPanel(d.alerts!)),
    ];
    final current = panels.isEmpty ? null : panels[_page % panels.length];
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Row(children: [
        for (final s in _wallStates)
          Expanded(
            child: Container(
              margin: const EdgeInsets.only(right: 14),
              padding: const EdgeInsets.symmetric(vertical: 22, horizontal: 20),
              decoration: BoxDecoration(color: c.surface, borderRadius: BorderRadius.circular(AppRadius.lg), border: Border.all(color: c.border)),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Row(children: [
                  Container(width: 10, height: 10, decoration: BoxDecoration(color: s.$3, shape: BoxShape.circle)),
                  const SizedBox(width: 8),
                  Text(s.$2, style: TextStyle(color: c.textSecondary, fontSize: 16)),
                ]),
                const SizedBox(height: 8),
                Text('${d.totals[s.$1] ?? 0}', style: TextStyle(fontSize: 54, fontWeight: FontWeight.w700, color: s.$3, height: 1)),
              ]),
            ),
          ),
        if (d.rankings?.companyAverage != null)
          Expanded(
            child: Container(
              padding: const EdgeInsets.symmetric(vertical: 22, horizontal: 20),
              decoration: BoxDecoration(color: c.surface, borderRadius: BorderRadius.circular(AppRadius.lg), border: Border.all(color: c.border)),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text('Average score', style: TextStyle(color: c.textSecondary, fontSize: 16)),
                const SizedBox(height: 8),
                Text(d.rankings!.companyAverage!.toStringAsFixed(1), style: const TextStyle(fontSize: 54, fontWeight: FontWeight.w700, height: 1)),
              ]),
            ),
          ),
      ]),
      const SizedBox(height: 18),
      Expanded(
        child: current == null
            ? Center(child: Text('Live status only for your role.', style: TextStyle(color: c.textMuted, fontSize: 20)))
            : AnimatedSwitcher(
                duration: const Duration(milliseconds: 400),
                child: Container(
                  key: ValueKey(current.$1),
                  padding: const EdgeInsets.all(24),
                  decoration: BoxDecoration(color: c.surface, borderRadius: BorderRadius.circular(AppRadius.lg), border: Border.all(color: c.border)),
                  child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                    Text(current.$1, style: const TextStyle(fontSize: 24, fontWeight: FontWeight.w700)),
                    const SizedBox(height: 14),
                    Expanded(child: current.$2),
                  ]),
                ),
              ),
      ),
      const SizedBox(height: 8),
      Text('Updated ${DateFormat('h:mm:ss a').format(d.at)} · refreshes every 10 seconds', style: TextStyle(color: c.textMuted, fontSize: 12)),
    ]);
  }

  Widget _rankList(List<RankRow> rows, {required bool good}) {
    final c = context.colors;
    if (rows.isEmpty) return Center(child: Text('No scores yet today.', style: TextStyle(color: c.textMuted, fontSize: 20)));
    return ListView(children: [
      for (final r in rows)
        Padding(
          padding: const EdgeInsets.symmetric(vertical: 7),
          child: Row(children: [
            SizedBox(width: 44, child: Text('${r.rank}', style: TextStyle(color: c.textMuted, fontSize: 22))),
            Expanded(child: Text(r.employeeName, style: const TextStyle(fontSize: 22, fontWeight: FontWeight.w600))),
            Text(r.branchName, style: TextStyle(color: c.textMuted, fontSize: 16)),
            const SizedBox(width: 28),
            Text(r.average.toStringAsFixed(1), style: TextStyle(fontSize: 26, fontWeight: FontWeight.w700, color: good ? AppColors.accent : AppColors.danger)),
          ]),
        ),
    ]);
  }

  Widget _alertPanel(AlertSummary a) {
    final c = context.colors;
    if (a.open == 0) return const Center(child: Text('No open alerts.', style: TextStyle(color: AppColors.accent, fontSize: 26)));
    return ListView(children: [
      Text('${a.open} open · ${a.criticalOpen} critical', style: TextStyle(color: a.criticalOpen > 0 ? AppColors.danger : c.textSecondary, fontSize: 24, fontWeight: FontWeight.w700)),
      const SizedBox(height: 12),
      for (final e in a.byKind.entries)
        Padding(
          padding: const EdgeInsets.symmetric(vertical: 6),
          child: Row(children: [
            Icon(alertIcon(e.key), size: 24, color: c.textSecondary),
            const SizedBox(width: 14),
            Expanded(child: Text(alertKinds[e.key] ?? e.key, style: const TextStyle(fontSize: 22))),
            Text('${e.value}', style: const TextStyle(fontSize: 26, fontWeight: FontWeight.w700)),
          ]),
        ),
    ]);
  }
}
