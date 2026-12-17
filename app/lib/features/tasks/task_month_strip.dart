import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/providers.dart';
import '../../core/theme.dart';

/// "This month" at a glance: how many tasks are due in the month, by board column, with a month picker.
class TaskMonthStrip extends ConsumerStatefulWidget {
  const TaskMonthStrip({super.key});

  @override
  ConsumerState<TaskMonthStrip> createState() => _TaskMonthStripState();
}

class _TaskMonthStripState extends ConsumerState<TaskMonthStrip> {
  DateTime _month = DateTime(DateTime.now().year, DateTime.now().month);
  Map<String, dynamic>? _d;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final d = await ref.read(apiClientProvider).get('/tasks/summary', query: {'month': DateFormat('yyyy-MM').format(_month)}) as Map<String, dynamic>;
      if (mounted) setState(() => _d = d);
    } catch (_) {/* the board below still works */}
  }

  void _shift(int by) {
    setState(() {
      _month = DateTime(_month.year, _month.month + by);
      _d = null;
    });
    _load();
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final d = _d;
    Widget chip(String label, String key, Color color) => Container(
          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
          decoration: BoxDecoration(color: color.withValues(alpha: 0.12), borderRadius: BorderRadius.circular(10)),
          child: Row(mainAxisSize: MainAxisSize.min, children: [
            Text(d == null ? '-' : '${d[key]}', style: TextStyle(fontWeight: FontWeight.w800, fontSize: 18, color: color)),
            const SizedBox(width: 8),
            Text(label, style: TextStyle(color: c.textSecondary, fontSize: 12)),
          ]),
        );
    return Wrap(spacing: 10, runSpacing: 8, crossAxisAlignment: WrapCrossAlignment.center, children: [
      IconButton(tooltip: 'Earlier month', visualDensity: VisualDensity.compact, onPressed: () => _shift(-1), icon: const Icon(Icons.chevron_left)),
      Text(DateFormat('MMMM yyyy').format(_month), style: const TextStyle(fontWeight: FontWeight.w700)),
      IconButton(tooltip: 'Later month', visualDensity: VisualDensity.compact, onPressed: () => _shift(1), icon: const Icon(Icons.chevron_right)),
      chip('To do', 'todo', AppColors.info),
      chip('In progress', 'in_progress', AppColors.primary),
      chip('In review', 'review', AppColors.warning),
      chip('Done', 'done', AppColors.accent),
      chip('Overdue', 'overdue', AppColors.danger),
    ]);
  }
}
