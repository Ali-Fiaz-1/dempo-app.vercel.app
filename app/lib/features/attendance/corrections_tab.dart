import 'package:flutter/services.dart';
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

class CorrectionRequest {
  CorrectionRequest.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        employeeName = (j['employee'] as Map)['full_name'] as String,
        employeeCode = (j['employee'] as Map)['employee_code'] as String,
        date = DateTime.parse(j['work_date'] as String),
        checkIn = (j['check_in_time'] as String?)?.substring(0, 5),
        checkOut = (j['check_out_time'] as String?)?.substring(0, 5),
        reason = j['reason'] as String,
        status = j['status'] as String,
        decidedBy = (j['decided_by'] as Map?)?['full_name'] as String?,
        comment = j['decision_comment'] as String?;

  final String id;
  final String employeeName;
  final String employeeCode;
  final DateTime date;
  final String? checkIn;
  final String? checkOut;
  final String reason;
  final String status; // pending | approved | rejected | cancelled
  final String? decidedBy;
  final String? comment;
}

class CorrectionsApi {
  CorrectionsApi(this._api);

  final ApiClient _api;

  Future<List<CorrectionRequest>> list({String? status}) async {
    final d = await _api.get('/corrections', query: {'status': status, 'page_size': 100}) as Map<String, dynamic>;
    return (d['items'] as List).map((e) => CorrectionRequest.fromJson(e as Map<String, dynamic>)).toList();
  }

  Future<void> create({required DateTime date, String? checkIn, String? checkOut, required String reason}) => _api.post('/corrections', data: {
        'work_date': isoDate(date),
        'check_in_time': checkIn == null ? null : '$checkIn:00',
        'check_out_time': checkOut == null ? null : '$checkOut:00',
        'reason': reason,
      });

  Future<void> approve(String id) => _api.post('/corrections/$id/approve', data: {});

  Future<void> reject(String id, String comment) => _api.post('/corrections/$id/reject', data: {'comment': comment});

  Future<void> cancel(String id) => _api.post('/corrections/$id/cancel');
}

final correctionsApiProvider = Provider<CorrectionsApi>((ref) => CorrectionsApi(ref.watch(apiClientProvider)));

Color _statusColor(String s) => switch (s) {
      'approved' => AppColors.accent,
      'pending' => AppColors.warning,
      'rejected' => AppColors.danger,
      _ => const Color(0xFF8A97AB),
    };

/// "Corrections" tab: an employee asks to fix a day ("I forgot to check out"); a manager or HR approves or rejects.
class CorrectionsTab extends ConsumerStatefulWidget {
  const CorrectionsTab({super.key});

  @override
  ConsumerState<CorrectionsTab> createState() => _CorrectionsTabState();
}

class _CorrectionsTabState extends ConsumerState<CorrectionsTab> {
  List<CorrectionRequest>? _items;
  String? _error;
  String? _status = 'pending';

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final items = await ref.read(correctionsApiProvider).list(status: _status);
      if (mounted) {
        setState(() {
          _items = items;
          _error = null;
        });
      }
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

  Future<void> _ask() async {
    final sent = await showDialog<bool>(context: context, builder: (_) => const _AskDialog());
    if (sent == true) _load();
  }

  Future<void> _reject(CorrectionRequest r) async {
    final comment = TextEditingController();
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text("Reject ${r.employeeName}'s request?"),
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
    await _run(() => ref.read(correctionsApiProvider).reject(r.id, text), 'Request rejected.');
  }

  @override
  Widget build(BuildContext context) {
    final me = ref.watch(currentUserProvider);
    final c = context.colors;
    final canApprove = me.can(Perm.attendanceApprove);
    final canAsk = me.can(Perm.attendanceSelf) && me.employeeId != null;
    final day = DateFormat('EEE d MMM');
    final items = _items;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            DropdownButton<String?>(
              value: _status,
              underline: const SizedBox.shrink(),
              items: const [
                DropdownMenuItem(value: 'pending', child: Text('Waiting')),
                DropdownMenuItem(value: 'approved', child: Text('Approved')),
                DropdownMenuItem(value: 'rejected', child: Text('Rejected')),
                DropdownMenuItem(value: null, child: Text('All')),
              ],
              onChanged: (v) {
                setState(() {
                  _status = v;
                  _items = null;
                });
                _load();
              },
            ),
            const Spacer(),
            if (canAsk) FilledButton.icon(onPressed: _ask, icon: const Icon(Icons.edit_calendar_outlined, size: 18), label: const Text('Ask for a correction')),
          ],
        ),
        const SizedBox(height: 12),
        Expanded(
          child: _error != null
              ? ErrorView(message: _error!, onRetry: _load)
              : items == null
                  ? const SkeletonList()
                  : items.isEmpty
                      ? const EmptyState(icon: Icons.edit_calendar_outlined, title: 'No correction requests', message: 'Forgot to check out? Ask for a correction here.')
                      : ListView.separated(
                          itemCount: items.length,
                          separatorBuilder: (_, _) => const SizedBox(height: 8),
                          itemBuilder: (_, i) {
                            final r = items[i];
                            final mine = r.employeeCode == me.employeeCode;
                            final times = [if (r.checkIn != null) 'in ${t12(r.checkIn)}', if (r.checkOut != null) 'out ${t12(r.checkOut)}'].join(' · ');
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
                                          Text('${day.format(r.date)} · $times', style: TextStyle(color: c.textSecondary)),
                                          Text(r.reason, style: TextStyle(color: c.textMuted, fontSize: 13)),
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
                                                FilledButton(onPressed: () => _run(() => ref.read(correctionsApiProvider).approve(r.id), 'Approved. The times were updated.'), child: const Text('Approve')),
                                                OutlinedButton(onPressed: () => _reject(r), child: const Text('Reject')),
                                              ],
                                            ),
                                          ),
                                        if (mine && r.status == 'pending')
                                          TextButton(onPressed: () => _run(() => ref.read(correctionsApiProvider).cancel(r.id), 'Request cancelled.'), child: const Text('Cancel request')),
                                      ],
                                    ),
                                  ],
                                ),
                              ),
                            );
                          },
                        ),
        ),
      ],
    );
  }
}

class _AskDialog extends ConsumerStatefulWidget {
  const _AskDialog();

  @override
  ConsumerState<_AskDialog> createState() => _AskDialogState();
}

class _AskDialogState extends ConsumerState<_AskDialog> {
  DateTime _date = DateTime.now().subtract(const Duration(days: 1));
  TimeOfDay? _in;
  TimeOfDay? _out;
  final _reason = TextEditingController();
  bool _saving = false;
  String? _error;

  @override
  void dispose() {
    _reason.dispose();
    super.dispose();
  }

  String? _hhmm(TimeOfDay? t) => t == null ? null : '${t.hour.toString().padLeft(2, '0')}:${t.minute.toString().padLeft(2, '0')}';

  Future<void> _save() async {
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await ref.read(correctionsApiProvider).create(date: _date, checkIn: _hhmm(_in), checkOut: _hhmm(_out), reason: _reason.text.trim());
      if (mounted) {
        Navigator.of(context).pop(true);
        AppToast.show(context, 'Request sent to your manager.', kind: ToastKind.success);
      }
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final f = DateFormat('EEE d MMM yyyy');
    return AlertDialog(
      title: const Text('Ask for a correction'),
      content: SizedBox(
        width: 420,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            if (_error != null) Padding(padding: const EdgeInsets.only(bottom: 12), child: Text(_error!, style: const TextStyle(color: AppColors.danger))),
            InkWell(
              onTap: () async {
                final now = DateTime.now();
                final p = await showDatePicker(context: context, initialDate: _date, firstDate: now.subtract(const Duration(days: 14)), lastDate: now);
                if (p != null) setState(() => _date = p);
              },
              child: InputDecorator(decoration: const InputDecoration(labelText: 'Day', suffixIcon: Icon(Icons.event_outlined, size: 18)), child: Text(f.format(_date))),
            ),
            const SizedBox(height: 14),
            Row(
              children: [
                Expanded(
                  child: InkWell(
                    onTap: () async {
                      final t = await showTimePicker(context: context, initialTime: _in ?? const TimeOfDay(hour: 9, minute: 0));
                      if (t != null) setState(() => _in = t);
                    },
                    child: InputDecorator(decoration: const InputDecoration(labelText: 'Check-in'), child: Text(_hhmm(_in) ?? 'Keep as recorded')),
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: InkWell(
                    onTap: () async {
                      final t = await showTimePicker(context: context, initialTime: _out ?? const TimeOfDay(hour: 17, minute: 0));
                      if (t != null) setState(() => _out = t);
                    },
                    child: InputDecorator(decoration: const InputDecoration(labelText: 'Check-out'), child: Text(_hhmm(_out) ?? 'Keep as recorded')),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 14),
            TextField(
              controller: _reason,
              maxLines: 2,
              inputFormatters: [LengthLimitingTextInputFormatter(500)],
              decoration: const InputDecoration(labelText: 'Why? (for example: I forgot to check out)'),
            ),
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
