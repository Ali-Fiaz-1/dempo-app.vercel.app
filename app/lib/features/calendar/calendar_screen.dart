import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/providers.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';

class CalendarEvent {
  CalendarEvent.fromJson(Map<String, dynamic> j)
      : day = DateTime.parse(j['day'] as String),
        kind = j['kind'] as String,
        title = j['title'] as String,
        detail = j['detail'] as String?,
        link = j['link'] as String?;

  final DateTime day;
  final String kind;
  final String title;
  final String? detail;
  final String? link;
}

/// One month ("2026-12") of the signed-in person's shifts, meetings, leave, holidays and task dates.
final calendarProvider = FutureProvider.autoDispose.family<List<CalendarEvent>, String>((ref, month) async {
  final data = await ref.watch(apiClientProvider).get('/calendar', query: {'month': month}) as List;
  return data.map((e) => CalendarEvent.fromJson(e as Map<String, dynamic>)).toList();
});

const _kinds = <String, (String, Color)>{
  'holiday': ('Holiday', AppColors.danger),
  'leave': ('Leave', AppColors.warning),
  'meeting': ('Meeting', AppColors.primary),
  'task': ('Task due', AppColors.info),
  'shift': ('Shift', AppColors.accent),
};

Color _colorOf(String kind) => _kinds[kind]?.$2 ?? AppColors.primary;

/// A month grid with coloured dots; the events of the chosen day are listed under it.
class CalendarScreen extends ConsumerStatefulWidget {
  const CalendarScreen({super.key, this.today});

  /// Overridden in tests.
  final DateTime? today;

  @override
  ConsumerState<CalendarScreen> createState() => _CalendarScreenState();
}

class _CalendarScreenState extends ConsumerState<CalendarScreen> {
  late final DateTime _today = DateUtils.dateOnly(widget.today ?? DateTime.now());
  late DateTime _month = DateTime(_today.year, _today.month);
  late DateTime _day = _today;

  void _move(int months) => setState(() {
        _month = DateTime(_month.year, _month.month + months);
        _day = DateUtils.isSameMonth(_month, _today) ? _today : _month;
      });

  @override
  Widget build(BuildContext context) {
    final key = DateFormat('yyyy-MM').format(_month);
    final data = ref.watch(calendarProvider(key));
    return SingleChildScrollView(
      padding: const EdgeInsets.all(24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const PageHeader(title: 'Calendar', subtitle: 'Your shifts, meetings, leave, holidays and task dates'),
          const SizedBox(height: 16),
          Row(
            children: [
              IconButton(tooltip: 'Previous month', onPressed: () => _move(-1), icon: const Icon(Icons.chevron_left)),
              Expanded(child: Text(DateFormat('MMMM yyyy').format(_month), textAlign: TextAlign.center, style: context.text.titleMedium?.copyWith(fontWeight: FontWeight.w800))),
              IconButton(tooltip: 'Next month', onPressed: () => _move(1), icon: const Icon(Icons.chevron_right)),
            ],
          ),
          const SizedBox(height: 8),
          data.when(
            loading: () => const Padding(padding: EdgeInsets.all(48), child: Center(child: CircularProgressIndicator())),
            error: (e, _) => ErrorView(message: '$e', onRetry: () => ref.invalidate(calendarProvider(key))),
            data: (events) => Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Card(child: Padding(padding: const EdgeInsets.all(12), child: _grid(context, events))),
                const SizedBox(height: 10),
                Wrap(spacing: 16, runSpacing: 6, children: [
                  for (final kind in _kinds.values)
                    Row(mainAxisSize: MainAxisSize.min, children: [_dot(kind.$2), const SizedBox(width: 6), Text(kind.$1, style: const TextStyle(fontSize: 12))]),
                ]),
                const SizedBox(height: 16),
                _dayList(context, events),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _dot(Color color) => Container(width: 8, height: 8, decoration: BoxDecoration(color: color, shape: BoxShape.circle));

  Widget _grid(BuildContext context, List<CalendarEvent> events) {
    final c = context.colors;
    final blanks = _month.weekday - 1; // the week starts on Monday
    final count = DateUtils.getDaysInMonth(_month.year, _month.month);
    final cells = <Widget>[
      for (var i = 0; i < blanks; i++) const SizedBox.shrink(),
      for (var d = 1; d <= count; d++) _cell(context, DateTime(_month.year, _month.month, d), events),
    ];
    while (cells.length % 7 != 0) {
      cells.add(const SizedBox.shrink());
    }
    return Column(children: [
      Row(children: [
        for (final name in const ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'])
          Expanded(child: Center(child: Text(name, style: TextStyle(color: c.textMuted, fontSize: 12, fontWeight: FontWeight.w700)))),
      ]),
      const SizedBox(height: 6),
      for (var week = 0; week < cells.length; week += 7) Row(children: [for (final cell in cells.sublist(week, week + 7)) Expanded(child: cell)]),
    ]);
  }

  Widget _cell(BuildContext context, DateTime day, List<CalendarEvent> events) {
    final c = context.colors;
    final kinds = {for (final e in events) if (DateUtils.isSameDay(e.day, day)) e.kind};
    final selected = DateUtils.isSameDay(day, _day);
    final today = DateUtils.isSameDay(day, _today);
    return Padding(
      padding: const EdgeInsets.all(2),
      child: InkWell(
        key: ValueKey('day-${day.day}'),
        borderRadius: BorderRadius.circular(AppRadius.md),
        onTap: () => setState(() => _day = day),
        child: Container(
          height: 54,
          decoration: BoxDecoration(
            color: selected ? AppColors.primary.withValues(alpha: 0.18) : null,
            borderRadius: BorderRadius.circular(AppRadius.md),
            border: Border.all(color: selected || today ? AppColors.primary : c.border),
          ),
          child: Column(mainAxisAlignment: MainAxisAlignment.center, children: [
            Text('${day.day}', style: TextStyle(fontWeight: today ? FontWeight.w800 : FontWeight.w600)),
            const SizedBox(height: 4),
            SizedBox(height: 8, child: Row(mainAxisAlignment: MainAxisAlignment.center, children: [for (final k in kinds.take(4)) Padding(padding: const EdgeInsets.symmetric(horizontal: 1), child: _dot(_colorOf(k)))])),
          ]),
        ),
      ),
    );
  }

  Widget _dayList(BuildContext context, List<CalendarEvent> events) {
    final mine = events.where((e) => DateUtils.isSameDay(e.day, _day)).toList();
    return SectionCard(
      title: DateFormat('EEEE, d MMMM').format(_day),
      child: mine.isEmpty
          ? const EmptyView(message: 'Nothing on this day', icon: Icons.event_available_outlined)
          : Column(children: [
              for (final e in mine)
                ListTile(
                  contentPadding: EdgeInsets.zero,
                  leading: _dot(_colorOf(e.kind)),
                  minLeadingWidth: 12,
                  title: Text(e.title, style: const TextStyle(fontWeight: FontWeight.w700)),
                  subtitle: Text([_kinds[e.kind]?.$1 ?? e.kind, ?e.detail].join(' · ')),
                  trailing: e.link == null ? null : const Icon(Icons.chevron_right),
                  onTap: e.link == null ? null : () => context.go(e.link!),
                ),
            ]),
    );
  }
}
