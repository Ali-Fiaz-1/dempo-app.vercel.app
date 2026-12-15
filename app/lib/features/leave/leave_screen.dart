import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';

import '../../core/api_client.dart';
import '../../core/models.dart';
import '../../core/permissions.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import '../auth/auth_controller.dart';
import 'leave_api.dart';

Color _statusColor(String s) => switch (s) {
      'approved' => AppColors.accent,
      'pending' => AppColors.warning,
      'rejected' => AppColors.danger,
      _ => const Color(0xFF8A97AB),
    };

/// Leave (ATND-09): balance, request leave, and approve or reject the team's requests.
class LeaveScreen extends ConsumerStatefulWidget {
  const LeaveScreen({super.key});

  @override
  ConsumerState<LeaveScreen> createState() => _LeaveScreenState();
}

class _LeaveScreenState extends ConsumerState<LeaveScreen> {
  List<LeaveBalance>? _balances;
  PageResult<LeaveRequest>? _result;
  String? _status;
  int _page = 1;
  String? _error;
  static final _day = DateFormat('d MMM');

  bool get _isSelf {
    final me = ref.read(currentUserProvider);
    return me.can(Perm.attendanceSelf) && me.employeeId != null;
  }

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final api = ref.read(leaveApiProvider);
      final balances = _isSelf ? await api.balance() : null;
      final result = await api.requests(status: _status, page: _page);
      if (!mounted) return;
      setState(() {
        _balances = balances;
        _result = result;
        _error = null;
      });
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    }
  }

  Future<void> _request() async {
    final saved = await showDialog<bool>(context: context, builder: (_) => _RequestDialog(balances: _balances ?? const []));
    if (saved == true) _load();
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

  Future<void> _reject(LeaveRequest r) async {
    final comment = TextEditingController();
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text('Reject ${r.employeeName}\'s request?'),
        content: TextField(controller: comment, autofocus: true, maxLines: 2, decoration: const InputDecoration(labelText: 'Reason (required, the employee sees it)')),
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
    await _run(() => ref.read(leaveApiProvider).reject(r.id, text), 'Request rejected.');
  }

  @override
  Widget build(BuildContext context) {
    final me = ref.watch(currentUserProvider);
    final c = context.colors;
    final canApprove = me.can(Perm.attendanceApprove);
    final res = _result;
    return Padding(
      padding: const EdgeInsets.all(24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          PageHeader(
            title: 'Leave',
            subtitle: canApprove ? 'Your balance and your team\'s requests' : 'Your balance and requests',
            actions: [if (_isSelf) FilledButton.icon(onPressed: _request, icon: const Icon(Icons.add, size: 18), label: const Text('Request leave'))],
          ),
          const SizedBox(height: 16),
          if (_balances != null)
            Wrap(
              spacing: 12,
              runSpacing: 12,
              children: [
                for (final b in _balances!)
                  SizedBox(
                    width: 200,
                    child: StatCard(
                      label: '${leaveTypeLabel(b.type)} leave',
                      value: '${b.remaining}',
                      caption: 'of ${b.quota} days left${b.pending > 0 ? ' · ${b.pending} pending' : ''}',
                      icon: Icons.beach_access_outlined,
                      color: b.remaining == 0 ? AppColors.danger : AppColors.primary,
                    ),
                  ),
              ],
            ),
          const SizedBox(height: 16),
          Wrap(
            spacing: 8,
            children: [
              for (final s in const [null, 'pending', 'approved', 'rejected', 'cancelled'])
                ChoiceChip(
                  label: Text(s == null ? 'All' : s[0].toUpperCase() + s.substring(1)),
                  selected: _status == s,
                  onSelected: (_) {
                    setState(() {
                      _status = s;
                      _page = 1;
                    });
                    _load();
                  },
                ),
            ],
          ),
          const SizedBox(height: 12),
          Expanded(
            child: _error != null
                ? ErrorView(message: _error!, onRetry: _load)
                : res == null
                    ? const SkeletonList()
                    : res.items.isEmpty
                        ? EmptyState(
                            icon: Icons.beach_access_outlined,
                            title: 'No leave requests',
                            message: _status == null ? 'Requests will appear here.' : 'Nothing with this status.',
                          )
                        : Column(
                            children: [
                              Expanded(
                                child: ListView.separated(
                                  itemCount: res.items.length,
                                  separatorBuilder: (_, _) => const SizedBox(height: 8),
                                  itemBuilder: (_, i) {
                                    final r = res.items[i];
                                    final mine = r.employeeCode == me.employeeCode;
                                    return HoverCard(
                                      child: Padding(
                                        padding: const EdgeInsets.all(16),
                                        child: Row(
                                          crossAxisAlignment: CrossAxisAlignment.start,
                                          children: [
                                            AppAvatar(name: r.employeeName, size: 40),
                                            const SizedBox(width: 14),
                                            Expanded(
                                              child: Column(
                                                crossAxisAlignment: CrossAxisAlignment.start,
                                                children: [
                                                  Text(mine ? 'You' : r.employeeName, style: const TextStyle(fontWeight: FontWeight.w600)),
                                                  Text(
                                                    '${leaveTypeLabel(r.type)} · ${_day.format(r.start)}${r.start == r.end ? '' : ' – ${_day.format(r.end)}'} · ${r.days} ${r.days == 1 ? 'day' : 'days'}',
                                                    style: TextStyle(color: c.textSecondary),
                                                  ),
                                                  if (r.reason != null) Text(r.reason!, style: TextStyle(color: c.textMuted, fontSize: 13)),
                                                  if (r.comment != null) Text('${r.decidedBy ?? 'Manager'}: ${r.comment}', style: TextStyle(color: c.textMuted, fontSize: 13, fontStyle: FontStyle.italic)),
                                                ],
                                              ),
                                            ),
                                            Column(
                                              crossAxisAlignment: CrossAxisAlignment.end,
                                              children: [
                                                AppBadge(r.status[0].toUpperCase() + r.status.substring(1), color: _statusColor(r.status)),
                                                if (r.status == 'pending' && canApprove && !mine)
                                                  Padding(
                                                    padding: const EdgeInsets.only(top: 8),
                                                    child: Wrap(
                                                      spacing: 6,
                                                      children: [
                                                        FilledButton(onPressed: () => _run(() => ref.read(leaveApiProvider).approve(r.id), 'Request approved.'), child: const Text('Approve')),
                                                        OutlinedButton(onPressed: () => _reject(r), child: const Text('Reject')),
                                                      ],
                                                    ),
                                                  ),
                                                if (mine && (r.status == 'pending' || r.status == 'approved') && !r.end.isBefore(DateTime.now().subtract(const Duration(days: 1))))
                                                  TextButton(onPressed: () => _run(() => ref.read(leaveApiProvider).cancel(r.id), 'Request cancelled.'), child: const Text('Cancel request')),
                                              ],
                                            ),
                                          ],
                                        ),
                                      ),
                                    );
                                  },
                                ),
                              ),
                              Row(
                                mainAxisAlignment: MainAxisAlignment.end,
                                children: [
                                  Text('${res.firstIndex}–${res.lastIndex} of ${res.total}', style: TextStyle(color: c.textSecondary)),
                                  IconButton(onPressed: res.hasPrevious ? () { setState(() => _page--); _load(); } : null, icon: const Icon(Icons.chevron_left)),
                                  IconButton(onPressed: res.hasNext ? () { setState(() => _page++); _load(); } : null, icon: const Icon(Icons.chevron_right)),
                                ],
                              ),
                            ],
                          ),
          ),
        ],
      ),
    );
  }
}

class _RequestDialog extends ConsumerStatefulWidget {
  const _RequestDialog({required this.balances});

  final List<LeaveBalance> balances;

  @override
  ConsumerState<_RequestDialog> createState() => _RequestDialogState();
}

class _RequestDialogState extends ConsumerState<_RequestDialog> {
  String _type = 'annual';
  DateTimeRange? _range;
  final _reason = TextEditingController();
  bool _saving = false;
  String? _error;

  @override
  void dispose() {
    _reason.dispose();
    super.dispose();
  }

  Future<void> _pick() async {
    final now = DateTime.now();
    final p = await showDateRangePicker(context: context, firstDate: now.subtract(const Duration(days: 30)), lastDate: DateTime(now.year + 1, 12, 31), initialDateRange: _range);
    if (p != null) setState(() => _range = p);
  }

  Future<void> _save() async {
    if (_range == null) {
      setState(() => _error = 'Choose the dates.');
      return;
    }
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await ref.read(leaveApiProvider).create(type: _type, start: _range!.start, end: _range!.end, reason: _reason.text.trim());
      if (mounted) {
        Navigator.of(context).pop(true);
        AppToast.show(context, 'Request sent for approval.', kind: ToastKind.success);
      }
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final f = DateFormat('d MMM yyyy');
    final left = widget.balances.where((b) => b.type == _type).firstOrNull?.remaining;
    return AlertDialog(
      title: const Text('Request leave'),
      content: SizedBox(
        width: 420,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            if (_error != null) Padding(padding: const EdgeInsets.only(bottom: 12), child: Text(_error!, style: const TextStyle(color: AppColors.danger))),
            DropdownButtonFormField<String>(
              initialValue: _type,
              decoration: InputDecoration(labelText: 'Type', helperText: left == null ? null : '$left days left'),
              items: [for (final t in leaveTypes) DropdownMenuItem(value: t, child: Text(leaveTypeLabel(t)))],
              onChanged: (v) => setState(() => _type = v ?? _type),
            ),
            const SizedBox(height: 14),
            InkWell(
              onTap: _pick,
              child: InputDecorator(
                decoration: const InputDecoration(labelText: 'Dates', suffixIcon: Icon(Icons.date_range_outlined, size: 18)),
                child: Text(_range == null ? 'Choose dates' : '${f.format(_range!.start)} – ${f.format(_range!.end)}'),
              ),
            ),
            const SizedBox(height: 14),
            TextField(controller: _reason, maxLines: 2, decoration: const InputDecoration(labelText: 'Reason (optional)')),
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
