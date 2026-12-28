import 'dart:ui' as ui;
import 'dart:math' as math;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/providers.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';

class ChartDay {
  ChartDay.fromJson(Map<String, dynamic> j)
      : label = j['label'] as String,
        value = (j['value'] as num?)?.toDouble();

  final String label;
  final double? value;
}

class LowPerformer {
  LowPerformer.fromJson(Map<String, dynamic> j)
      : name = j['name'] as String,
        detail = j['detail'] as String,
        score = (j['score'] as num).toDouble();

  final String name;
  final String detail;
  final double score;
}

class ActivityItem {
  ActivityItem.fromJson(Map<String, dynamic> j)
      : kind = j['kind'] as String,
        text = j['text'] as String,
        at = DateTime.parse(j['at'] as String).toLocal();

  final String kind;
  final String text;
  final DateTime at;
}

class DashboardCharts {
  DashboardCharts.fromJson(Map<String, dynamic> j)
      : totalPeople = j['total_people'] as int? ?? 0,
        presentToday = j['present_today'] as int? ?? 0,
        tasksCompleted = (j['tasks_completed'] as num?)?.toDouble(),
        attendance = (j['attendance'] as List).map((e) => ChartDay.fromJson(e as Map<String, dynamic>)).toList(),
        efficiency = (j['efficiency'] as List).map((e) => ChartDay.fromJson(e as Map<String, dynamic>)).toList(),
        average = (j['average_efficiency'] as num?)?.toDouble(),
        change = (j['efficiency_change'] as num?)?.toDouble(),
        low = (j['low_performers'] as List).map((e) => LowPerformer.fromJson(e as Map<String, dynamic>)).toList(),
        activities = (j['activities'] as List).map((e) => ActivityItem.fromJson(e as Map<String, dynamic>)).toList();

  final int totalPeople;
  final int presentToday;
  final double? tasksCompleted;
  final List<ChartDay> attendance;
  final List<ChartDay> efficiency;
  final double? average;
  final double? change;
  final List<LowPerformer> low;
  final List<ActivityItem> activities;
}

final dashboardChartsProvider = FutureProvider.autoDispose<DashboardCharts>((ref) async {
  return DashboardCharts.fromJson(await ref.watch(apiClientProvider).get('/dashboard/charts') as Map<String, dynamic>);
});

/// The Figma dashboard blocks: Attendance Overview (bars), Efficiency Trend (line), Low Performers, Recent Activities.
class DashboardChartsSection extends ConsumerWidget {
  const DashboardChartsSection({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final data = ref.watch(dashboardChartsProvider);
    return data.when(
      loading: () => const SkeletonList(rows: 3),
      error: (e, _) => ErrorView(message: friendlyError(e), onRetry: () => ref.invalidate(dashboardChartsProvider)),
      data: (d) => Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          CardGrid(minTileWidth: 380, maxColumns: 2, children: [
            SectionCard(
              title: 'Attendance Overview',
              subtitle: 'People present each day, last 7 days',
              child: SizedBox(height: 190, child: _BarChart(days: d.attendance)),
            ),
            SectionCard(
              title: 'Efficiency Trend',
              subtitle: d.average == null
                  ? 'No scores yet'
                  : 'Average ${d.average!.toStringAsFixed(1)}%${d.change == null ? '' : ' · ${d.change! >= 0 ? '+' : ''}${d.change!.toStringAsFixed(1)} vs last week'}',
              child: SizedBox(height: 190, child: _LineChart(days: d.efficiency)),
            ),
          ]),
          const SizedBox(height: 16),
          CardGrid(minTileWidth: 380, maxColumns: 2, children: [
            SectionCard(title: 'Low Performers', subtitle: 'Lowest average score, last 7 days', child: _LowList(items: d.low)),
            SectionCard(title: 'Recent Activities', child: _ActivityList(items: d.activities)),
          ]),
        ],
      ),
    );
  }
}

class _BarChart extends StatelessWidget {
  const _BarChart({required this.days});

  final List<ChartDay> days;

  @override
  Widget build(BuildContext context) => CustomPaint(
        painter: _BarPainter(days, context.colors.textMuted, context.colors.border, AppColors.accent),
        size: Size.infinite,
      );
}

class _BarPainter extends CustomPainter {
  _BarPainter(this.days, this.text, this.grid, this.bar);

  final List<ChartDay> days;
  final Color text;
  final Color grid;
  final Color bar;

  void _label(Canvas c, String s, Offset at, {bool right = false}) {
    final tp = TextPainter(text: TextSpan(text: s, style: TextStyle(color: text, fontSize: 11)), textDirection: ui.TextDirection.ltr)..layout();
    tp.paint(c, right ? Offset(at.dx - tp.width, at.dy - tp.height / 2) : Offset(at.dx - tp.width / 2, at.dy));
  }

  @override
  void paint(Canvas canvas, Size size) {
    const left = 34.0, bottom = 22.0;
    final h = size.height - bottom, w = size.width - left;
    final line = Paint()..color = grid..strokeWidth = 1;
    for (final v in [0, 25, 50, 75, 100]) {
      final y = h - h * v / 100;
      canvas.drawLine(Offset(left, y), Offset(size.width, y), line);
      _label(canvas, '$v%', Offset(left - 6, y), right: true);
    }
    final slot = w / math.max(days.length, 1);
    for (var i = 0; i < days.length; i++) {
      final v = (days[i].value ?? 0).clamp(0, 100);
      final bw = math.min(26.0, slot * 0.5);
      final x = left + slot * i + (slot - bw) / 2;
      final rect = RRect.fromRectAndCorners(Rect.fromLTWH(x, h - h * v / 100, bw, h * v / 100), topLeft: const Radius.circular(6), topRight: const Radius.circular(6));
      canvas.drawRRect(rect, Paint()..shader = LinearGradient(colors: [bar, bar.withValues(alpha: 0.55)], begin: Alignment.topCenter, end: Alignment.bottomCenter).createShader(rect.outerRect));
      _label(canvas, days[i].label, Offset(left + slot * i + slot / 2, h + 5));
    }
  }

  @override
  bool shouldRepaint(_BarPainter old) => old.days != days || old.bar != bar || old.text != text;
}

class _LineChart extends StatelessWidget {
  const _LineChart({required this.days});

  final List<ChartDay> days;

  @override
  Widget build(BuildContext context) => CustomPaint(
        painter: _LinePainter(days, context.colors.textMuted, context.colors.border, AppColors.accent),
        size: Size.infinite,
      );
}

class _LinePainter extends CustomPainter {
  _LinePainter(this.days, this.text, this.grid, this.color);

  final List<ChartDay> days;
  final Color text;
  final Color grid;
  final Color color;

  void _label(Canvas c, String s, Offset at, {bool right = false}) {
    final tp = TextPainter(text: TextSpan(text: s, style: TextStyle(color: text, fontSize: 11)), textDirection: ui.TextDirection.ltr)..layout();
    tp.paint(c, right ? Offset(at.dx - tp.width, at.dy - tp.height / 2) : Offset(at.dx - tp.width / 2, at.dy));
  }

  @override
  void paint(Canvas canvas, Size size) {
    const left = 34.0, bottom = 22.0;
    final h = size.height - bottom, w = size.width - left - 6;
    final gridPaint = Paint()..color = grid..strokeWidth = 1;
    for (final v in [0, 25, 50, 75, 100]) {
      final y = h - h * v / 100;
      canvas.drawLine(Offset(left, y), Offset(size.width, y), gridPaint);
      _label(canvas, '$v%', Offset(left - 6, y), right: true);
    }
    final step = w / math.max(days.length - 1, 1);
    final pts = <Offset>[
      for (var i = 0; i < days.length; i++)
        if (days[i].value != null) Offset(left + step * i, h - h * days[i].value!.clamp(0, 100) / 100),
    ];
    for (var i = 0; i < days.length; i += 3) {
      _label(canvas, days[i].label, Offset(left + step * i, h + 5));
    }
    if (pts.isEmpty) {
      _label(canvas, 'No scores yet', Offset(size.width / 2, h / 2));
      return;
    }
    final path = Path()..moveTo(pts.first.dx, pts.first.dy);
    for (final p in pts.skip(1)) {
      path.lineTo(p.dx, p.dy);
    }
    final area = Path.from(path)..lineTo(pts.last.dx, h)..lineTo(pts.first.dx, h)..close();
    canvas.drawPath(area, Paint()..shader = LinearGradient(colors: [color.withValues(alpha: 0.28), color.withValues(alpha: 0)], begin: Alignment.topCenter, end: Alignment.bottomCenter).createShader(Rect.fromLTWH(left, 0, w, h)));
    canvas.drawPath(path, Paint()..color = color..style = PaintingStyle.stroke..strokeWidth = 2.5..strokeJoin = StrokeJoin.round);
    for (final p in pts) {
      canvas.drawCircle(p, 3.5, Paint()..color = color);
    }
  }

  @override
  bool shouldRepaint(_LinePainter old) => old.days != days || old.color != color || old.text != text;
}

class _LowList extends StatelessWidget {
  const _LowList({required this.items});

  final List<LowPerformer> items;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    if (items.isEmpty) return Text('No scores yet.', style: TextStyle(color: c.textMuted));
    return Column(
      children: [
        for (final p in items)
          Padding(
            padding: const EdgeInsets.symmetric(vertical: 7),
            child: Row(children: [
              CircleAvatar(radius: 18, backgroundColor: AppColors.primary.withValues(alpha: 0.18), child: Text(p.name.isEmpty ? '?' : p.name[0], style: const TextStyle(fontWeight: FontWeight.w700))),
              const SizedBox(width: 12),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(p.name, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontWeight: FontWeight.w700)),
                  Text(p.detail, maxLines: 1, overflow: TextOverflow.ellipsis, style: TextStyle(color: c.textMuted, fontSize: 12)),
                ]),
              ),
              Text('${p.score.round()}%', style: TextStyle(fontWeight: FontWeight.w800, fontSize: 16, color: p.score < 50 ? AppColors.danger : AppColors.warning)),
            ]),
          ),
      ],
    );
  }
}

class _ActivityList extends StatelessWidget {
  const _ActivityList({required this.items});

  final List<ActivityItem> items;

  static IconData _icon(String kind) => switch (kind) {
        'attendance' => Icons.how_to_reg_outlined,
        'task' => Icons.task_alt_outlined,
        _ => Icons.beach_access_outlined,
      };

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    if (items.isEmpty) return Text('Nothing yet.', style: TextStyle(color: c.textMuted));
    final today = DateTime.now();
    String when(DateTime t) => t.year == today.year && t.month == today.month && t.day == today.day ? DateFormat('h:mm a').format(t) : DateFormat('d MMM').format(t);
    return Column(
      children: [
        for (final a in items)
          Padding(
            padding: const EdgeInsets.symmetric(vertical: 7),
            child: Row(children: [
              Icon(_icon(a.kind), size: 18, color: AppColors.primary),
              const SizedBox(width: 12),
              Expanded(child: Text(a.text, maxLines: 1, overflow: TextOverflow.ellipsis)),
              const SizedBox(width: 8),
              Text(when(a.at), style: TextStyle(color: c.textMuted, fontSize: 12)),
            ]),
          ),
      ],
    );
  }
}
