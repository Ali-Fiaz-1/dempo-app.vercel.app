import 'corrections_tab.dart';
import 'roster_tab.dart';
import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';

import '../face/face_dialog.dart';
import '../../core/api_client.dart';
import '../../core/models.dart';
import '../../core/permissions.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import '../auth/auth_controller.dart';
import '../branches/branches_api.dart';
import 'attendance_api.dart';

Color dayColor(String status) => switch (status) {
      'present' => AppColors.accent,
      'late' => AppColors.warning,
      'absent' => AppColors.danger,
      'leave' => AppColors.info,
      'holiday' => AppColors.purple,
      _ => const Color(0xFF8A97AB),
    };

String dayLabel(String status) => switch (status) {
      'present' => 'Present',
      'late' => 'Late',
      'absent' => 'Absent',
      'leave' => 'On leave',
      'holiday' => 'Holiday',
      'off' => 'Off day',
      'not_marked' => 'Not marked',
      'upcoming' => 'Upcoming',
      _ => status,
    };

/// Attendance (ATND-03, 04, 07): my day with check-in and out, team view, records and corrections.
class AttendanceScreen extends ConsumerWidget {
  const AttendanceScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final me = ref.watch(currentUserProvider);
    final mine = me.can(Perm.attendanceSelf) && me.employeeId != null;
    final team = me.canAny([Perm.attendanceManage, Perm.attendanceApprove]);
    final tabs = [if (mine) 'My day', if (team) 'Team', if (team) 'Records', if (mine || team) 'Corrections', if (mine || team) 'Roster'];
    return DefaultTabController(
      length: tabs.length,
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const PageHeader(title: 'Attendance', subtitle: 'Check in, see who is here, and fix mistakes'),
            const SizedBox(height: 12),
            if (tabs.length > 1) TabBar(isScrollable: true, tabAlignment: TabAlignment.start, tabs: [for (final t in tabs) Tab(text: t)]),
            const SizedBox(height: 12),
            Expanded(
              child: TabBarView(children: [if (mine) const _MyDayTab(), if (team) const _TeamTab(), if (team) const _RecordsTab(), if (mine || team) const CorrectionsTab(), if (mine || team) const RosterTab()]),
            ),
          ],
        ),
      ),
    );
  }
}

class _MyDayTab extends ConsumerStatefulWidget {
  const _MyDayTab();

  @override
  ConsumerState<_MyDayTab> createState() => _MyDayTabState();
}

class _MyDayTabState extends ConsumerState<_MyDayTab> {
  TodayInfo? _today;
  CalendarMonth? _month;
  late DateTime _shown = DateTime(DateTime.now().year, DateTime.now().month);
  String? _error;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final api = ref.read(attendanceApiProvider);
      final results = await Future.wait([api.today(), api.calendar(DateFormat('yyyy-MM').format(_shown))]);
      if (!mounted) return;
      setState(() {
        _today = results[0] as TodayInfo;
        _month = results[1] as CalendarMonth;
        _error = null;
      });
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    }
  }

  /// [withFace]: prove the face first (opens the camera), then check in or out with the proof.
  Future<void> _act(bool checkIn, {bool withFace = false}) async {
    String? token;
    if (withFace) {
      if (!(_today?.faceEnrolled ?? false)) {
        final enrolled = await showFaceDialog(context, FaceMode.enrol);
        if (enrolled != true) return;
        await _load();
      }
      if (!mounted) return;
      final proof = await showFaceDialog(context, FaceMode.verify);
      if (proof is! String) return;
      token = proof;
    }
    setState(() => _busy = true);
    try {
      final api = ref.read(attendanceApiProvider);
      await (checkIn ? api.checkIn(faceToken: token) : api.checkOut(faceToken: token));
      if (mounted) AppToast.show(context, checkIn ? 'You are checked in. Have a good day!' : 'You are checked out. See you tomorrow.', kind: ToastKind.success);
      await _load();
    } on ApiException catch (e) {
      if (mounted) AppToast.show(context, e.message, kind: ToastKind.error);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _move(int by) async {
    setState(() => _shown = DateTime(_shown.year, _shown.month + by));
    try {
      final m = await ref.read(attendanceApiProvider).calendar(DateFormat('yyyy-MM').format(_shown));
      if (mounted) setState(() => _month = m);
    } on ApiException catch (e) {
      if (mounted) AppToast.show(context, e.message, kind: ToastKind.error);
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_error != null) return ErrorView(message: _error!, onRetry: _load);
    final t = _today;
    if (t == null) return const SkeletonCards();
    final c = context.colors;
    final r = t.record;
    final blocked = t.networkRule && t.onOfficeNetwork == false;
    final String headline;
    if (t.dayType != 'working') {
      headline = t.dayType == 'holiday' ? 'Holiday: ${t.note}' : (t.dayType == 'leave' ? 'You are on ${t.note} leave' : 'Off day');
    } else if (r?.checkIn == null) {
      headline = 'You have not checked in yet';
    } else if (r?.checkOut == null) {
      headline = 'Checked in at ${t12(r!.checkIn)}';
    } else {
      headline = 'Day complete';
    }
    return ListView(
      children: [
        SectionCard(
          title: DateFormat('EEEE, d MMMM').format(DateTime.now()),
          subtitle: t.shift == null ? 'No shift assigned' : '${t.shift!.name} shift  ${t12(t.shift!.start)} – ${t12(t.shift!.end)}  ·  ${t.shift!.graceMinutes} min grace',
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(headline, style: context.text.headlineSmall?.copyWith(fontWeight: FontWeight.w700)),
              const SizedBox(height: 14),
              Wrap(
                spacing: 12,
                runSpacing: 12,
                children: [
                  if (t.faceMode != 'face')
                    FilledButton.icon(
                      onPressed: t.canCheckIn && t.dayType == 'working' && !blocked && !_busy ? () => _act(true) : null,
                      icon: const Icon(Icons.login_rounded, size: 18),
                      label: const Text('Check in'),
                    ),
                  if (t.faceMode != 'button')
                    FilledButton.icon(
                      onPressed: t.canCheckIn && t.dayType == 'working' && !blocked && !_busy ? () => _act(true, withFace: true) : null,
                      icon: const Icon(Icons.face_retouching_natural, size: 18),
                      label: const Text('Check in with face'),
                    ),
                  if (t.faceMode != 'face')
                    OutlinedButton.icon(
                      onPressed: t.canCheckOut && !blocked && !_busy ? () => _act(false) : null,
                      icon: const Icon(Icons.logout_rounded, size: 18),
                      label: const Text('Check out'),
                    ),
                  if (t.faceMode != 'button')
                    OutlinedButton.icon(
                      onPressed: t.canCheckOut && !blocked && !_busy ? () => _act(false, withFace: true) : null,
                      icon: const Icon(Icons.face_outlined, size: 18),
                      label: const Text('Check out with face'),
                    ),
                ],
              ),
              if (t.networkRule) ...[
                const SizedBox(height: 12),
                Row(
                  children: [
                    Icon(blocked ? Icons.wifi_off_rounded : Icons.wifi_rounded, size: 18, color: blocked ? AppColors.danger : AppColors.accent),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        blocked ? 'You are not on the office network. Connect to the office Wi-Fi to check in.' : 'You are on the office network.',
                        style: TextStyle(color: blocked ? AppColors.danger : c.textSecondary),
                      ),
                    ),
                  ],
                ),
              ],
              if (r != null && r.checkIn != null) ...[
                const SizedBox(height: 16),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    AppBadge(dayLabel(r.status), color: dayColor(r.status)),
                    if (r.lateMinutes > 0) AppBadge('${minutesText(r.lateMinutes)} late', color: AppColors.warning, dot: false),
                    if (r.checkOut != null) AppBadge('Worked ${minutesText(r.presentMinutes)}', color: AppColors.info, dot: false),
                    if (r.breakMinutes > 0) AppBadge('Breaks ${minutesText(r.breakMinutes)}', color: AppColors.purple, dot: false),
                  ],
                ),
              ],
            ],
          ),
        ),
        const SizedBox(height: 16),
        SectionCard(
          title: DateFormat('MMMM yyyy').format(_shown),
          subtitle: _month == null
              ? null
              : [for (final k in ['present', 'late', 'absent', 'leave']) if ((_month!.totals[k] ?? 0) > 0) '${_month!.totals[k]} ${dayLabel(k).toLowerCase()}'].join('  ·  '),
          child: Column(
            children: [
              Row(
                mainAxisAlignment: MainAxisAlignment.end,
                children: [
                  IconButton(tooltip: 'Previous month', onPressed: () => _move(-1), icon: const Icon(Icons.chevron_left)),
                  IconButton(tooltip: 'Next month', onPressed: () => _move(1), icon: const Icon(Icons.chevron_right)),
                ],
              ),
              if (_month != null) _CalendarGrid(month: _shown, days: _month!.days),
            ],
          ),
        ),
      ],
    );
  }
}

class _CalendarGrid extends StatelessWidget {
  const _CalendarGrid({required this.month, required this.days});

  final DateTime month;
  final List<CalendarDay> days;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final lead = DateTime(month.year, month.month, 1).weekday - 1;
    const names = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
    final cells = <Widget>[
      for (final n in names) Center(child: Text(n, style: TextStyle(color: c.textMuted, fontSize: 12))),
      for (var i = 0; i < lead; i++) const SizedBox.shrink(),
      for (final d in days)
        Tooltip(
          message: [
            DateFormat('d MMM').format(d.date),
            dayLabel(d.status),
            if (d.note != null) d.note!,
            if (d.checkIn != null) '${t12(d.checkIn)} – ${t12(d.checkOut)}',
          ].join('\n'),
          child: Container(
            decoration: BoxDecoration(
              color: dayColor(d.status).withValues(alpha: d.status == 'off' || d.status == 'upcoming' || d.status == 'n/a' ? 0.08 : 0.20),
              borderRadius: BorderRadius.circular(AppRadius.sm),
              border: Border.all(color: dayColor(d.status).withValues(alpha: 0.5)),
            ),
            alignment: Alignment.center,
            child: Text('${d.date.day}', style: const TextStyle(fontWeight: FontWeight.w600, fontFeatures: tabularFigures)),
          ),
        ),
    ];
    return Column(
      children: [
        GridView.count(
          crossAxisCount: 7,
          shrinkWrap: true,
          physics: const NeverScrollableScrollPhysics(),
          mainAxisSpacing: 6,
          crossAxisSpacing: 6,
          childAspectRatio: 2.2,
          children: cells,
        ),
        const SizedBox(height: 12),
        Wrap(
          spacing: 12,
          runSpacing: 6,
          children: [
            for (final s in ['present', 'late', 'absent', 'leave', 'holiday'])
              Row(mainAxisSize: MainAxisSize.min, children: [
                Container(width: 10, height: 10, decoration: BoxDecoration(color: dayColor(s), shape: BoxShape.circle)),
                const SizedBox(width: 6),
                Text(dayLabel(s), style: TextStyle(color: c.textSecondary, fontSize: 12)),
              ]),
          ],
        ),
      ],
    );
  }
}

final _branchListProvider = FutureProvider.autoDispose<List<Branch>>((ref) => ref.watch(branchesApiProvider).list());

class _TeamTab extends ConsumerStatefulWidget {
  const _TeamTab();

  @override
  ConsumerState<_TeamTab> createState() => _TeamTabState();
}

class _TeamTabState extends ConsumerState<_TeamTab> {
  DateTime _date = DateTime.now();
  String? _branch;
  DailySummary? _data;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final d = await ref.read(attendanceApiProvider).daily(_date, branchId: _branch);
      if (!mounted) return;
      setState(() {
        _data = d;
        _error = null;
      });
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    }
  }

  bool get _isToday {
    final n = DateTime.now();
    return _date.year == n.year && _date.month == n.month && _date.day == n.day;
  }

  Future<void> _mark(DailyRow r, String action) async {
    try {
      await ref.read(attendanceApiProvider).mark(r.employeeId, action);
      if (mounted) AppToast.show(context, action == 'check_in' ? '${r.name} is checked in.' : '${r.name} is checked out.', kind: ToastKind.success);
      _load();
    } on ApiException catch (e) {
      if (mounted) AppToast.show(context, e.message, kind: ToastKind.error);
    }
  }

  Future<void> _pick() async {
    final p = await showDatePicker(context: context, initialDate: _date, firstDate: DateTime(2024), lastDate: DateTime.now());
    if (p != null) {
      setState(() => _date = p);
      _load();
    }
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final me = ref.watch(currentUserProvider);
    final branches = ref.watch(_branchListProvider).value ?? const <Branch>[];
    final data = _data;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Wrap(
          spacing: 12,
          runSpacing: 12,
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            OutlinedButton.icon(style: kFilterButton, onPressed: _pick, icon: const Icon(Icons.calendar_today_outlined, size: 18), label: Text(DateFormat('EEE, d MMM yyyy').format(_date))),
            if (me.role.scope == 'all')
              SizedBox(
                width: 220,
                child: DropdownButtonFormField<String?>(
                  initialValue: _branch,
                  isDense: true,
                  decoration: const InputDecoration(labelText: 'Branch'),
                  items: [const DropdownMenuItem(value: null, child: Text('All branches')), for (final b in branches) DropdownMenuItem(value: b.id, child: Text(b.name))],
                  onChanged: (v) {
                    setState(() => _branch = v);
                    _load();
                  },
                ),
              ),
            if (data != null)
              for (final k in ['present', 'late', 'absent', 'leave', 'not_marked'])
                if ((data.totals[k] ?? 0) > 0) AppBadge('${data.totals[k]} ${dayLabel(k).toLowerCase()}', color: dayColor(k)),
          ],
        ),
        const SizedBox(height: 14),
        Expanded(
          child: _error != null
              ? ErrorView(message: _error!, onRetry: _load)
              : data == null
                  ? const SkeletonList()
                  : data.rows.isEmpty
                      ? const EmptyState(title: 'Nobody to show', message: 'No employees match this day and branch.', icon: Icons.groups_outlined)
                      : ListView.separated(
                          itemCount: data.rows.length,
                          separatorBuilder: (_, _) => const SizedBox(height: 6),
                          itemBuilder: (_, i) {
                            final r = data.rows[i];
                            return HoverCard(
                              child: Padding(
                                padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
                                child: Row(
                                  children: [
                                    AppAvatar(name: r.name, size: 36),
                                    const SizedBox(width: 12),
                                    Expanded(
                                      child: Column(
                                        crossAxisAlignment: CrossAxisAlignment.start,
                                        children: [
                                          Text(r.name, style: const TextStyle(fontWeight: FontWeight.w600)),
                                          Text('${r.code} · ${r.branchName}', style: TextStyle(color: c.textMuted, fontSize: 12)),
                                        ],
                                      ),
                                    ),
                                    if (r.checkIn != null)
                                      Padding(
                                        padding: const EdgeInsets.only(right: 12),
                                        child: Text('${t12(r.checkIn)} – ${t12(r.checkOut)}', style: TextStyle(color: c.textSecondary, fontFeatures: tabularFigures)),
                                      ),
                                    if (r.lateMinutes > 0)
                                      Padding(padding: const EdgeInsets.only(right: 8), child: AppBadge('${r.lateMinutes}m late', color: AppColors.warning, dot: false)),
                                    AppBadge(dayLabel(r.status), color: dayColor(r.status)),
                                    if (_isToday && me.can(Perm.attendanceManage) && r.checkIn == null && const ['absent', 'not_marked'].contains(r.status))
                                      Padding(padding: const EdgeInsets.only(left: 10), child: OutlinedButton(onPressed: () => _mark(r, 'check_in'), child: const Text('Check in'))),
                                    if (_isToday && me.can(Perm.attendanceManage) && r.checkIn != null && r.checkOut == null)
                                      Padding(padding: const EdgeInsets.only(left: 10), child: OutlinedButton(onPressed: () => _mark(r, 'check_out'), child: const Text('Check out'))),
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

class _RecordsTab extends ConsumerStatefulWidget {
  const _RecordsTab();

  @override
  ConsumerState<_RecordsTab> createState() => _RecordsTabState();
}

class _RecordsTabState extends ConsumerState<_RecordsTab> {
  late DateTimeRange _range = DateTimeRange(start: DateTime.now().subtract(const Duration(days: 14)), end: DateTime.now());
  String? _status;
  int _page = 1;
  PageResult<AttendanceRecord>? _result;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final r = await ref.read(attendanceApiProvider).records(from: _range.start, to: _range.end, status: _status, page: _page);
      if (!mounted) return;
      setState(() {
        _result = r;
        _error = null;
      });
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    }
  }

  Future<void> _pickRange() async {
    final p = await showDateRangePicker(context: context, initialDateRange: _range, firstDate: DateTime(2024), lastDate: DateTime.now());
    if (p != null) {
      setState(() {
        _range = p;
        _page = 1;
      });
      _load();
    }
  }

  Future<void> _edit(AttendanceRecord r) async {
    final saved = await showDialog<bool>(context: context, builder: (_) => _CorrectionDialog(record: r));
    if (saved == true) _load();
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final canEdit = ref.watch(currentUserProvider).can(Perm.attendanceManage);
    final res = _result;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Wrap(
          spacing: 12,
          runSpacing: 12,
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            OutlinedButton.icon(
              style: kFilterButton,
              onPressed: _pickRange,
              icon: const Icon(Icons.date_range_outlined, size: 18),
              label: Text('${DateFormat('d MMM').format(_range.start)} – ${DateFormat('d MMM yyyy').format(_range.end)}'),
            ),
            SizedBox(
              width: 170,
              child: DropdownButtonFormField<String?>(
                initialValue: _status,
                isDense: true,
                decoration: const InputDecoration(labelText: 'Status'),
                items: const [
                  DropdownMenuItem(value: null, child: Text('All')),
                  DropdownMenuItem(value: 'present', child: Text('Present')),
                  DropdownMenuItem(value: 'late', child: Text('Late')),
                  DropdownMenuItem(value: 'absent', child: Text('Absent')),
                ],
                onChanged: (v) {
                  setState(() {
                    _status = v;
                    _page = 1;
                  });
                  _load();
                },
              ),
            ),
          ],
        ),
        const SizedBox(height: 14),
        Expanded(
          child: _error != null
              ? ErrorView(message: _error!, onRetry: _load)
              : res == null
                  ? const SkeletonList()
                  : res.items.isEmpty
                      ? const EmptyState(title: 'No entries', message: 'Nothing was recorded in this period.', icon: Icons.event_busy_outlined)
                      : Column(
                          children: [
                            Expanded(
                              child: ListView.separated(
                                itemCount: res.items.length,
                                separatorBuilder: (_, _) => const SizedBox(height: 6),
                                itemBuilder: (_, i) {
                                  final r = res.items[i];
                                  return HoverCard(
                                    child: Padding(
                                      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
                                      child: Row(
                                        children: [
                                          SizedBox(width: 84, child: Text(DateFormat('EEE d MMM').format(r.workDate), style: TextStyle(color: c.textSecondary))),
                                          Expanded(
                                            child: Column(
                                              crossAxisAlignment: CrossAxisAlignment.start,
                                              children: [
                                                Text(r.employeeName, style: const TextStyle(fontWeight: FontWeight.w600)),
                                                Text(
                                                  r.checkIn == null ? 'No check-in' : '${t12(r.checkIn)} – ${t12(r.checkOut)}${r.checkInSource == 'camera' ? '  · camera' : ''}${r.corrected ? '  · corrected' : ''}',
                                                  style: TextStyle(color: c.textMuted, fontSize: 12),
                                                ),
                                              ],
                                            ),
                                          ),
                                          if (r.lateMinutes > 0) Padding(padding: const EdgeInsets.only(right: 8), child: AppBadge('${r.lateMinutes}m late', color: AppColors.warning, dot: false)),
                                          AppBadge(dayLabel(r.status), color: dayColor(r.status)),
                                          if (canEdit) IconButton(tooltip: 'Correct', onPressed: () => _edit(r), icon: const Icon(Icons.edit_outlined, size: 18)),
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
    );
  }
}

/// ATND-03: a correction always needs a reason, and the old times stay in the audit log.
class _CorrectionDialog extends ConsumerStatefulWidget {
  const _CorrectionDialog({required this.record});

  final AttendanceRecord record;

  @override
  ConsumerState<_CorrectionDialog> createState() => _CorrectionDialogState();
}

class _CorrectionDialogState extends ConsumerState<_CorrectionDialog> {
  final _reason = TextEditingController();
  late TimeOfDay? _in = _parse(widget.record.checkIn);
  late TimeOfDay? _out = _parse(widget.record.checkOut);
  bool _saving = false;
  String? _error;

  static TimeOfDay? _parse(String? hhmm) {
    if (hhmm == null) return null;
    final p = hhmm.split(':');
    return TimeOfDay(hour: int.parse(p[0]), minute: int.parse(p[1]));
  }

  String _fmt(TimeOfDay t) => '${t.hour.toString().padLeft(2, '0')}:${t.minute.toString().padLeft(2, '0')}';

  @override
  void dispose() {
    _reason.dispose();
    super.dispose();
  }

  Future<void> _pick(bool checkIn) async {
    final p = await showTimePicker(context: context, initialTime: (checkIn ? _in : _out) ?? const TimeOfDay(hour: 9, minute: 0));
    if (p != null) setState(() => checkIn ? _in = p : _out = p);
  }

  Future<void> _save() async {
    if (_reason.text.trim().length < 3) {
      setState(() => _error = 'Write a short reason (at least 3 characters).');
      return;
    }
    setState(() {
      _saving = true;
      _error = null;
    });
    final day = isoDate(widget.record.workDate);
    try {
      await ref.read(attendanceApiProvider).correct(
            widget.record.id,
            reason: _reason.text.trim(),
            checkIn: _in == null ? null : '${day}T${_fmt(_in!)}:00',
            checkOut: _out == null ? null : '${day}T${_fmt(_out!)}:00',
            clearCheckOut: _out == null && widget.record.checkOut != null,
          );
      if (mounted) {
        Navigator.of(context).pop(true);
        AppToast.show(context, 'Entry corrected.', kind: ToastKind.success);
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
      title: Text('Correct ${widget.record.employeeName} · ${DateFormat('d MMM').format(widget.record.workDate)}'),
      content: SizedBox(
        width: 420,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            if (_error != null) Padding(padding: const EdgeInsets.only(bottom: 12), child: Text(_error!, style: const TextStyle(color: AppColors.danger))),
            Row(
              children: [
                Expanded(child: OutlinedButton(onPressed: () => _pick(true), child: Text('Check-in  ${_in == null ? '—' : _fmt(_in!)}'))),
                const SizedBox(width: 10),
                Expanded(child: OutlinedButton(onPressed: () => _pick(false), child: Text('Check-out  ${_out == null ? '—' : _fmt(_out!)}'))),
              ],
            ),
            if (_out != null) Align(alignment: Alignment.centerRight, child: TextButton(onPressed: () => setState(() => _out = null), child: const Text('Clear check-out'))),
            const SizedBox(height: 10),
            TextField(controller: _reason, maxLines: 2, decoration: const InputDecoration(labelText: 'Reason (required)')),
          ],
        ),
      ),
      actions: [
        TextButton(onPressed: _saving ? null : () => Navigator.of(context).pop(false), child: const Text('Cancel')),
        FilledButton(onPressed: _saving ? null : _save, child: const Text('Save correction')),
      ],
    );
  }
}
