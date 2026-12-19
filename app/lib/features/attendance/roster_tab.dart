import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/permissions.dart';
import '../../core/providers.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import '../auth/auth_controller.dart';
import 'attendance_api.dart' show isoDate;

class _Day {
  _Day.fromJson(Map<String, dynamic> j)
      : date = DateTime.parse(j['date'] as String),
        fromRoster = j['source'] == 'roster',
        works = j['works'] as bool,
        shiftName = (j['shift'] as Map?)?['name'] as String?,
        start = ((j['shift'] as Map?)?['start_time'] as String?)?.substring(0, 5),
        end = ((j['shift'] as Map?)?['end_time'] as String?)?.substring(0, 5);

  final DateTime date;
  final bool fromRoster;
  final bool works;
  final String? shiftName;
  final String? start;
  final String? end;
}

class _Row {
  _Row.fromJson(Map<String, dynamic> j)
      : id = j['employee_id'] as String,
        name = j['employee_name'] as String,
        branchId = j['branch_id'] as String,
        days = (j['days'] as List).map((e) => _Day.fromJson(e as Map<String, dynamic>)).toList();

  final String id;
  final String name;
  final String branchId;
  final List<_Day> days;
}

class _Swap {
  _Swap.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        requesterName = (j['requester'] as Map)['full_name'] as String,
        requesterCode = (j['requester'] as Map)['employee_code'] as String,
        partnerName = (j['partner'] as Map)['full_name'] as String,
        partnerCode = (j['partner'] as Map)['employee_code'] as String,
        date = DateTime.parse(j['work_date'] as String),
        reason = j['reason'] as String?,
        status = j['status'] as String,
        comment = j['decision_comment'] as String?;

  final String id;
  final String requesterName;
  final String requesterCode;
  final String partnerName;
  final String partnerCode;
  final DateTime date;
  final String? reason;
  final String status;
  final String? comment;
}

class _ShiftChoice {
  _ShiftChoice(Map<String, dynamic> j)
      : id = j['id'] as String,
        branchId = j['branch_id'] as String,
        name = j['name'] as String,
        label = '${j['name']} ${(j['start_time'] as String).substring(0, 5)}–${(j['end_time'] as String).substring(0, 5)}';

  final String id;
  final String branchId;
  final String name;
  final String label;
}

String _statusText(String s) => switch (s) {
      'pending_partner' => 'Waiting for your colleague',
      'pending_manager' => 'Waiting for a manager',
      'approved' => 'Approved',
      'rejected' => 'Rejected',
      _ => 'Cancelled',
    };

Color _statusColor(String s) => switch (s) {
      'approved' => AppColors.accent,
      'pending_partner' || 'pending_manager' => AppColors.warning,
      'rejected' => AppColors.danger,
      _ => const Color(0xFF8A97AB),
    };

/// "Roster" tab: the week's plan (who works which shift), planning for managers, and shift swaps between colleagues.
class RosterTab extends ConsumerStatefulWidget {
  const RosterTab({super.key});

  @override
  ConsumerState<RosterTab> createState() => _RosterTabState();
}

class _RosterTabState extends ConsumerState<RosterTab> {
  late DateTime _monday = _mondayOf(DateTime.now());
  List<_Row>? _rows;
  List<_Swap> _swaps = [];
  List<_ShiftChoice> _shifts = [];
  String? _error;

  static DateTime _mondayOf(DateTime d) {
    final day = DateTime(d.year, d.month, d.day);
    return day.subtract(Duration(days: day.weekday - 1));
  }

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final api = ref.read(apiClientProvider);
    try {
      final plan = await api.get('/roster', query: {'start': isoDate(_monday), 'end': isoDate(_monday.add(const Duration(days: 6)))}) as Map<String, dynamic>;
      final swaps = await api.get('/roster/swaps') as List;
      final me = ref.read(currentUserProvider);
      final shifts = me.can(Perm.attendanceManage) ? await api.get('/shifts') as List : <dynamic>[];
      if (!mounted) return;
      setState(() {
        _rows = (plan['rows'] as List).map((e) => _Row.fromJson(e as Map<String, dynamic>)).toList();
        _swaps = swaps.map((e) => _Swap.fromJson(e as Map<String, dynamic>)).toList();
        _shifts = shifts.map((e) => _ShiftChoice(e as Map<String, dynamic>)).toList();
        _error = null;
      });
    } catch (e) {
      if (mounted) setState(() => _error = friendlyError(e));
    }
  }

  Future<void> _run(Future<void> Function() action, String done) async {
    try {
      await action();
      if (mounted) AppToast.show(context, done, kind: ToastKind.success);
      _load();
    } on ApiException catch (e) {
      if (mounted) AppToast.show(context, e.message, kind: ToastKind.error);
    }
  }

  Future<void> _plan(_Row row, _Day day) async {
    final choices = _shifts.where((s) => s.branchId == row.branchId).toList();
    final f = DateFormat('EEE d MMM');
    final pick = await showDialog<String>(
      context: context,
      builder: (ctx) => SimpleDialog(
        title: Text('${row.name} · ${f.format(day.date)}'),
        children: [
          for (final s in choices) SimpleDialogOption(onPressed: () => Navigator.pop(ctx, 'shift:${s.id}'), child: Text(s.label)),
          SimpleDialogOption(onPressed: () => Navigator.pop(ctx, 'rest'), child: const Text('Rest day')),
          SimpleDialogOption(onPressed: () => Navigator.pop(ctx, 'usual'), child: const Text('Back to the usual shift')),
        ],
      ),
    );
    if (pick == null) return;
    final body = {
      'employee_ids': [row.id],
      'dates': [isoDate(day.date)],
      if (pick == 'usual') 'clear': true,
      if (pick.startsWith('shift:')) 'shift_id': pick.substring(6),
    };
    await _run(() => ref.read(apiClientProvider).put('/roster', data: body), 'Plan saved.');
  }

  Future<void> _ask() async {
    final sent = await showDialog<bool>(context: context, builder: (_) => const _SwapDialog());
    if (sent == true) _load();
  }

  Future<void> _reject(_Swap s) async {
    final comment = TextEditingController();
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Reject this swap?'),
        content: TextField(controller: comment, autofocus: true, maxLines: 2, decoration: const InputDecoration(labelText: 'Reason (required)')),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
          FilledButton(style: FilledButton.styleFrom(backgroundColor: AppColors.danger), onPressed: () => Navigator.pop(ctx, true), child: const Text('Reject')),
        ],
      ),
    );
    final text = comment.text.trim();
    comment.dispose();
    if (ok != true) return;
    if (text.isEmpty) {
      if (mounted) AppToast.show(context, 'Write a reason to reject.', kind: ToastKind.error);
      return;
    }
    await _run(() => ref.read(apiClientProvider).post('/roster/swaps/${s.id}/reject', data: {'comment': text}), 'Swap rejected.');
  }

  @override
  Widget build(BuildContext context) {
    final me = ref.watch(currentUserProvider);
    final c = context.colors;
    final canPlan = me.can(Perm.attendanceManage);
    final canApprove = me.can(Perm.attendanceApprove);
    final canAsk = me.can(Perm.attendanceSelf) && me.employeeId != null;
    final head = DateFormat('d MMM');
    final days = [for (var i = 0; i < 7; i++) _monday.add(Duration(days: i))];
    final api = ref.read(apiClientProvider);
    if (_error != null) return ErrorView(message: _error!, onRetry: _load);
    final rows = _rows;
    if (rows == null) return const SkeletonList();
    return ListView(
      children: [
        Row(
          children: [
            IconButton(onPressed: () { setState(() => _monday = _monday.subtract(const Duration(days: 7))); _load(); }, icon: const Icon(Icons.chevron_left)),
            Text('${head.format(days.first)} – ${DateFormat('d MMM yyyy').format(days.last)}', style: const TextStyle(fontWeight: FontWeight.w600)),
            IconButton(onPressed: () { setState(() => _monday = _monday.add(const Duration(days: 7))); _load(); }, icon: const Icon(Icons.chevron_right)),
            TextButton(onPressed: () { setState(() => _monday = _mondayOf(DateTime.now())); _load(); }, child: const Text('This week')),
            const Spacer(),
            if (canAsk) FilledButton.icon(onPressed: _ask, icon: const Icon(Icons.swap_horiz, size: 18), label: const Text('Ask to swap a day')),
          ],
        ),
        const SizedBox(height: 8),
        if (canPlan) Text('Tap a day to change someone\'s shift or give a rest day. Days that are already past cannot be changed.', style: TextStyle(color: c.textMuted, fontSize: 13)),
        const SizedBox(height: 8),
        SingleChildScrollView(
          scrollDirection: Axis.horizontal,
          child: DataTable(
            columnSpacing: 14,
            dataRowMinHeight: 52,
            dataRowMaxHeight: 60,
            columns: [
              const DataColumn(label: Text('Employee')),
              for (final d in days) DataColumn(label: Text(DateFormat('EEE d').format(d))),
            ],
            rows: [
              for (final r in rows)
                DataRow(cells: [
                  DataCell(Text(r.name, style: const TextStyle(fontWeight: FontWeight.w600))),
                  for (final d in r.days)
                    DataCell(
                      onTap: canPlan && !d.date.isBefore(DateTime(DateTime.now().year, DateTime.now().month, DateTime.now().day)) ? () => _plan(r, d) : null,
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 6),
                        decoration: BoxDecoration(
                          color: (d.fromRoster ? AppColors.primary : c.textMuted).withValues(alpha: d.works ? 0.14 : 0.06),
                          borderRadius: BorderRadius.circular(8),
                        ),
                        child: Column(
                          mainAxisAlignment: MainAxisAlignment.center,
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(d.works ? (d.shiftName ?? 'Work') : 'Off', style: TextStyle(fontWeight: FontWeight.w600, color: d.works ? null : c.textMuted)),
                            if (d.works && d.start != null) Text('${t12(d.start)}–${t12(d.end)}', style: TextStyle(color: c.textSecondary, fontSize: 12)),
                          ],
                        ),
                      ),
                    ),
                ]),
            ],
          ),
        ),
        const SizedBox(height: 20),
        Text('Swap requests', style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
        const SizedBox(height: 8),
        if (_swaps.isEmpty) Text('No swap requests.', style: TextStyle(color: c.textMuted)),
        for (final s in _swaps)
          Padding(
            padding: const EdgeInsets.only(bottom: 8),
            child: HoverCard(
              child: Padding(
                padding: const EdgeInsets.all(14),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text('${s.requesterName} ⇄ ${s.partnerName}', style: const TextStyle(fontWeight: FontWeight.w600)),
                          Text(DateFormat('EEE d MMM yyyy').format(s.date), style: TextStyle(color: c.textSecondary)),
                          if (s.reason != null) Text(s.reason!, style: TextStyle(color: c.textMuted, fontSize: 13)),
                          if (s.comment != null) Text(s.comment!, style: TextStyle(color: c.textMuted, fontSize: 13, fontStyle: FontStyle.italic)),
                        ],
                      ),
                    ),
                    Column(
                      crossAxisAlignment: CrossAxisAlignment.end,
                      children: [
                        AppBadge(_statusText(s.status), color: _statusColor(s.status)),
                        const SizedBox(height: 6),
                        if (s.status == 'pending_partner' && s.partnerCode == me.employeeCode)
                          Wrap(spacing: 6, children: [
                            FilledButton(onPressed: () => _run(() => api.post('/roster/swaps/${s.id}/answer', data: {'accept': true}), 'You agreed. A manager decides next.'), child: const Text('Agree')),
                            OutlinedButton(onPressed: () => _run(() => api.post('/roster/swaps/${s.id}/answer', data: {'accept': false}), 'You declined.'), child: const Text('Decline')),
                          ]),
                        if (s.status == 'pending_manager' && canApprove && s.requesterCode != me.employeeCode && s.partnerCode != me.employeeCode)
                          Wrap(spacing: 6, children: [
                            FilledButton(onPressed: () => _run(() => api.post('/roster/swaps/${s.id}/approve', data: {}), 'Swap approved. The plan is updated.'), child: const Text('Approve')),
                            OutlinedButton(onPressed: () => _reject(s), child: const Text('Reject')),
                          ]),
                        if (s.requesterCode == me.employeeCode && (s.status == 'pending_partner' || s.status == 'pending_manager'))
                          TextButton(onPressed: () => _run(() => api.post('/roster/swaps/${s.id}/cancel'), 'Request cancelled.'), child: const Text('Cancel request')),
                      ],
                    ),
                  ],
                ),
              ),
            ),
          ),
      ],
    );
  }
}

class _SwapDialog extends ConsumerStatefulWidget {
  const _SwapDialog();

  @override
  ConsumerState<_SwapDialog> createState() => _SwapDialogState();
}

class _SwapDialogState extends ConsumerState<_SwapDialog> {
  List<Map<String, dynamic>>? _colleagues;
  String? _partner;
  DateTime _date = DateTime.now().add(const Duration(days: 1));
  final _reason = TextEditingController();
  bool _saving = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    ref.read(apiClientProvider).get('/roster/colleagues').then((v) {
      if (mounted) setState(() => _colleagues = (v as List).cast<Map<String, dynamic>>());
    }).catchError((Object e) {
      if (mounted) setState(() => _error = friendlyError(e));
    });
  }

  @override
  void dispose() {
    _reason.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    if (_partner == null) {
      setState(() => _error = 'Choose a colleague.');
      return;
    }
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await ref.read(apiClientProvider).post('/roster/swaps', data: {'partner_id': _partner, 'work_date': isoDate(_date), 'reason': _reason.text.trim().isEmpty ? null : _reason.text.trim()});
      if (mounted) {
        Navigator.of(context).pop(true);
        AppToast.show(context, 'Request sent to your colleague.', kind: ToastKind.success);
      }
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('Ask to swap a day'),
      content: SizedBox(
        width: 420,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            if (_error != null) Padding(padding: const EdgeInsets.only(bottom: 12), child: Text(_error!, style: const TextStyle(color: AppColors.danger))),
            InkWell(
              onTap: () async {
                final now = DateTime.now();
                final p = await showDatePicker(context: context, initialDate: _date, firstDate: now.add(const Duration(days: 1)), lastDate: now.add(const Duration(days: 90)));
                if (p != null) setState(() => _date = p);
              },
              child: InputDecorator(decoration: const InputDecoration(labelText: 'Day', suffixIcon: Icon(Icons.event_outlined, size: 18)), child: Text(DateFormat('EEE d MMM yyyy').format(_date))),
            ),
            const SizedBox(height: 14),
            DropdownButtonFormField<String>(
              initialValue: _partner,
              decoration: const InputDecoration(labelText: 'Swap with'),
              items: [for (final e in _colleagues ?? const <Map<String, dynamic>>[]) DropdownMenuItem(value: e['id'] as String, child: Text(e['full_name'] as String))],
              onChanged: (v) => setState(() => _partner = v),
            ),
            const SizedBox(height: 14),
            TextField(controller: _reason, maxLines: 2, decoration: const InputDecoration(labelText: 'Reason (optional)')),
            const SizedBox(height: 8),
            Text('You take your colleague\'s plan for that day and they take yours. They must agree, then a manager approves.', style: TextStyle(color: context.colors.textMuted, fontSize: 12)),
          ],
        ),
      ),
      actions: [
        TextButton(onPressed: _saving ? null : () => Navigator.of(context).pop(false), child: const Text('Cancel')),
        FilledButton(onPressed: _saving ? null : _save, child: const Text('Send request')),
      ],
    );
  }
}
