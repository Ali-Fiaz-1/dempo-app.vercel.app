import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';

import '../../core/api_client.dart';
import '../../core/models.dart';
import '../../core/providers.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import '../attendance/attendance_api.dart';
import '../branches/branches_api.dart';
import '../leave/leave_api.dart';

class Holiday {
  Holiday.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        date = DateTime.parse(j['holiday_date'] as String),
        name = j['name'] as String,
        branchId = j['branch_id'] as String?;

  final String id;
  final DateTime date;
  final String name;
  final String? branchId;
}

final _branchesProvider = FutureProvider.autoDispose<List<Branch>>((ref) => ref.watch(branchesApiProvider).list());

/// Shifts, holidays and leave allowances (ATND-01, ATND-08, ATND-09).
class ShiftsScreen extends StatelessWidget {
  const ShiftsScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return const DefaultTabController(
      length: 3,
      child: Padding(
        padding: EdgeInsets.all(24),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            PageHeader(title: 'Shifts & holidays', subtitle: 'Working hours, the holiday calendar and yearly leave days'),
            SizedBox(height: 12),
            TabBar(isScrollable: true, tabAlignment: TabAlignment.start, tabs: [Tab(text: 'Shifts'), Tab(text: 'Holidays'), Tab(text: 'Leave days')]),
            SizedBox(height: 12),
            Expanded(child: TabBarView(children: [_ShiftsTab(), _HolidaysTab(), _PolicyTab()])),
          ],
        ),
      ),
    );
  }
}

String _hhmm(TimeOfDay t) => '${t.hour.toString().padLeft(2, '0')}:${t.minute.toString().padLeft(2, '0')}';
TimeOfDay _tod(String hhmm) => TimeOfDay(hour: int.parse(hhmm.substring(0, 2)), minute: int.parse(hhmm.substring(3, 5)));

class _ShiftsTab extends ConsumerStatefulWidget {
  const _ShiftsTab();

  @override
  ConsumerState<_ShiftsTab> createState() => _ShiftsTabState();
}

class _ShiftsTabState extends ConsumerState<_ShiftsTab> {
  List<ShiftInfo>? _shifts;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final s = await ref.read(attendanceApiProvider).shifts();
      if (!mounted) return;
      setState(() {
        _shifts = s;
        _error = null;
      });
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    }
  }

  Future<void> _form([ShiftInfo? shift]) async {
    final saved = await showDialog<bool>(context: context, builder: (_) => _ShiftDialog(shift: shift));
    if (saved == true) _load();
  }

  Future<void> _delete(ShiftInfo s) async {
    try {
      await ref.read(apiClientProvider).delete('/shifts/${s.id}');
      if (mounted) AppToast.show(context, 'Shift deleted.', kind: ToastKind.success);
      _load();
    } on ApiException catch (e) {
      if (mounted) AppToast.show(context, e.message, kind: ToastKind.error);
    }
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final branches = {for (final b in ref.watch(_branchesProvider).value ?? const <Branch>[]) b.id: b.name};
    if (_error != null) return ErrorView(message: _error!, onRetry: _load);
    final shifts = _shifts;
    if (shifts == null) return const SkeletonList();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        FilledButton.icon(onPressed: _form, icon: const Icon(Icons.add, size: 18), label: const Text('Add shift')),
        const SizedBox(height: 14),
        Expanded(
          child: shifts.isEmpty
              ? const EmptyState(icon: Icons.schedule_outlined, title: 'No shifts yet', message: 'Add a shift so lateness and breaks can be measured.')
              : ListView.separated(
                  itemCount: shifts.length,
                  separatorBuilder: (_, _) => const SizedBox(height: 8),
                  itemBuilder: (_, i) {
                    final s = shifts[i];
                    return HoverCard(
                      child: Padding(
                        padding: const EdgeInsets.all(16),
                        child: Row(
                          children: [
                            const Icon(Icons.schedule_rounded, color: AppColors.primary),
                            const SizedBox(width: 14),
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text('${s.name}  ·  ${t12(s.start)} – ${t12(s.end)}', style: const TextStyle(fontWeight: FontWeight.w600)),
                                  Text(
                                    '${branches[s.branchId] ?? 'Branch'} · ${s.graceMinutes} min grace · ${s.breakAllowance} min breaks · ${s.employeeCount} employees',
                                    style: TextStyle(color: c.textSecondary, fontSize: 13),
                                  ),
                                ],
                              ),
                            ),
                            IconButton(tooltip: 'Edit', onPressed: () => _form(s), icon: const Icon(Icons.edit_outlined, size: 18)),
                            IconButton(
                              tooltip: s.employeeCount > 0 ? 'In use' : 'Delete',
                              onPressed: s.employeeCount > 0 ? null : () => _delete(s),
                              icon: const Icon(Icons.delete_outline, size: 18, color: AppColors.danger),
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

class _ShiftDialog extends ConsumerStatefulWidget {
  const _ShiftDialog({this.shift});

  final ShiftInfo? shift;

  @override
  ConsumerState<_ShiftDialog> createState() => _ShiftDialogState();
}

class _ShiftDialogState extends ConsumerState<_ShiftDialog> {
  late final _name = TextEditingController(text: widget.shift?.name);
  late final _grace = TextEditingController(text: '${widget.shift?.graceMinutes ?? 10}');
  late final _breaks = TextEditingController(text: '${widget.shift?.breakAllowance ?? 60}');
  late TimeOfDay _start = _tod(widget.shift?.start ?? '09:00');
  late TimeOfDay _end = _tod(widget.shift?.end ?? '18:00');
  late String? _branch = widget.shift?.branchId;
  bool _saving = false;
  String? _error;

  @override
  void dispose() {
    _name.dispose();
    _grace.dispose();
    _breaks.dispose();
    super.dispose();
  }

  Future<void> _pick(bool start) async {
    final p = await showTimePicker(context: context, initialTime: start ? _start : _end);
    if (p != null) setState(() => start ? _start = p : _end = p);
  }

  Future<void> _save() async {
    if (_name.text.trim().length < 2 || (widget.shift == null && _branch == null)) {
      setState(() => _error = 'Enter a name${widget.shift == null ? ' and choose a branch' : ''}.');
      return;
    }
    setState(() {
      _saving = true;
      _error = null;
    });
    final body = {
      'name': _name.text.trim(),
      'start_time': '${_hhmm(_start)}:00',
      'end_time': '${_hhmm(_end)}:00',
      'grace_minutes': int.tryParse(_grace.text) ?? 10,
      'break_allowance_minutes': int.tryParse(_breaks.text) ?? 60,
    };
    try {
      final api = ref.read(apiClientProvider);
      if (widget.shift == null) {
        await api.post('/shifts', data: {...body, 'branch_id': _branch});
      } else {
        await api.patch('/shifts/${widget.shift!.id}', data: body);
      }
      if (mounted) {
        Navigator.of(context).pop(true);
        AppToast.show(context, 'Shift saved.', kind: ToastKind.success);
      }
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final branches = ref.watch(_branchesProvider).value ?? const <Branch>[];
    return AlertDialog(
      title: Text(widget.shift == null ? 'Add shift' : 'Edit shift'),
      content: SizedBox(
        width: 420,
        child: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              if (_error != null) Padding(padding: const EdgeInsets.only(bottom: 12), child: Text(_error!, style: const TextStyle(color: AppColors.danger))),
              TextField(controller: _name, decoration: const InputDecoration(labelText: 'Name', hintText: 'General')),
              if (widget.shift == null) ...[
                const SizedBox(height: 14),
                DropdownButtonFormField<String>(
                  initialValue: branches.any((b) => b.id == _branch) ? _branch : null,
                  decoration: const InputDecoration(labelText: 'Branch'),
                  items: [for (final b in branches.where((b) => b.status == 'active')) DropdownMenuItem(value: b.id, child: Text(b.name))],
                  onChanged: (v) => setState(() => _branch = v),
                ),
              ],
              const SizedBox(height: 14),
              Row(
                children: [
                  Expanded(child: OutlinedButton(onPressed: () => _pick(true), child: Text('Starts  ${_hhmm(_start)}'))),
                  const SizedBox(width: 10),
                  Expanded(child: OutlinedButton(onPressed: () => _pick(false), child: Text('Ends  ${_hhmm(_end)}'))),
                ],
              ),
              const SizedBox(height: 14),
              Row(
                children: [
                  Expanded(child: TextField(controller: _grace, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'Grace (min)'))),
                  const SizedBox(width: 10),
                  Expanded(child: TextField(controller: _breaks, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'Break allowance (min)'))),
                ],
              ),
            ],
          ),
        ),
      ),
      actions: [
        TextButton(onPressed: _saving ? null : () => Navigator.of(context).pop(false), child: const Text('Cancel')),
        FilledButton(onPressed: _saving ? null : _save, child: const Text('Save')),
      ],
    );
  }
}

class _HolidaysTab extends ConsumerStatefulWidget {
  const _HolidaysTab();

  @override
  ConsumerState<_HolidaysTab> createState() => _HolidaysTabState();
}

class _HolidaysTabState extends ConsumerState<_HolidaysTab> {
  int _year = DateTime.now().year;
  List<Holiday>? _items;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final data = await ref.read(apiClientProvider).get('/holidays', query: {'year': _year}) as List;
      if (!mounted) return;
      setState(() {
        _items = data.map((e) => Holiday.fromJson(e as Map<String, dynamic>)).toList();
        _error = null;
      });
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    }
  }

  Future<void> _add() async {
    final name = TextEditingController();
    DateTime? date;
    String? branch;
    final branches = ref.read(_branchesProvider).value ?? const <Branch>[];
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setLocal) => AlertDialog(
          title: const Text('Add holiday'),
          content: SizedBox(
            width: 400,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                TextField(controller: name, autofocus: true, decoration: const InputDecoration(labelText: 'Name', hintText: 'Eid ul Fitr')),
                const SizedBox(height: 14),
                InkWell(
                  onTap: () async {
                    final p = await showDatePicker(context: ctx, initialDate: DateTime(_year, DateTime.now().month, DateTime.now().day), firstDate: DateTime(_year), lastDate: DateTime(_year, 12, 31));
                    if (p != null) setLocal(() => date = p);
                  },
                  child: InputDecorator(
                    decoration: const InputDecoration(labelText: 'Date', suffixIcon: Icon(Icons.calendar_today_outlined, size: 18)),
                    child: Text(date == null ? 'Choose a date' : DateFormat('d MMM yyyy').format(date!)),
                  ),
                ),
                const SizedBox(height: 14),
                DropdownButtonFormField<String?>(
                  initialValue: branch,
                  decoration: const InputDecoration(labelText: 'Applies to'),
                  items: [const DropdownMenuItem(value: null, child: Text('Every branch')), for (final b in branches) DropdownMenuItem(value: b.id, child: Text(b.name))],
                  onChanged: (v) => setLocal(() => branch = v),
                ),
              ],
            ),
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
            FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Add')),
          ],
        ),
      ),
    );
    final text = name.text.trim();
    name.dispose();
    if (ok != true || date == null || text.length < 2) return;
    try {
      await ref.read(apiClientProvider).post('/holidays', data: {'holiday_date': isoDate(date!), 'name': text, 'branch_id': branch});
      _load();
    } on ApiException catch (e) {
      if (mounted) AppToast.show(context, e.message, kind: ToastKind.error);
    }
  }

  Future<void> _remove(Holiday h) async {
    try {
      await ref.read(apiClientProvider).delete('/holidays/${h.id}');
      _load();
    } on ApiException catch (e) {
      if (mounted) AppToast.show(context, e.message, kind: ToastKind.error);
    }
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    if (_error != null) return ErrorView(message: _error!, onRetry: _load);
    final items = _items;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            IconButton(onPressed: () { setState(() => _year--); _load(); }, icon: const Icon(Icons.chevron_left)),
            Text('$_year', style: context.text.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
            IconButton(onPressed: () { setState(() => _year++); _load(); }, icon: const Icon(Icons.chevron_right)),
            const SizedBox(width: 12),
            FilledButton.icon(onPressed: _add, icon: const Icon(Icons.add, size: 18), label: const Text('Add holiday')),
          ],
        ),
        const SizedBox(height: 12),
        Expanded(
          child: items == null
              ? const SkeletonList()
              : items.isEmpty
                  ? const EmptyState(icon: Icons.celebration_outlined, title: 'No holidays this year', message: 'Holidays never count as absence and never lower a score.')
                  : ListView.separated(
                      itemCount: items.length,
                      separatorBuilder: (_, _) => const SizedBox(height: 6),
                      itemBuilder: (_, i) {
                        final h = items[i];
                        return HoverCard(
                          child: ListTile(
                            leading: const Icon(Icons.celebration_outlined, color: AppColors.purple),
                            title: Text(h.name, style: const TextStyle(fontWeight: FontWeight.w600)),
                            subtitle: Text('${DateFormat('EEEE, d MMMM').format(h.date)}${h.branchId == null ? '' : '  ·  one branch'}', style: TextStyle(color: c.textSecondary)),
                            trailing: IconButton(tooltip: 'Remove', onPressed: () => _remove(h), icon: const Icon(Icons.delete_outline, color: AppColors.danger)),
                          ),
                        );
                      },
                    ),
        ),
      ],
    );
  }
}

class _PolicyTab extends ConsumerStatefulWidget {
  const _PolicyTab();

  @override
  ConsumerState<_PolicyTab> createState() => _PolicyTabState();
}

class _PolicyTabState extends ConsumerState<_PolicyTab> {
  Map<String, TextEditingController>? _fields;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    for (final c in _fields?.values ?? const <TextEditingController>[]) {
      c.dispose();
    }
    super.dispose();
  }

  Future<void> _load() async {
    try {
      final p = await ref.read(leaveApiProvider).policy();
      if (!mounted) return;
      setState(() => _fields = {for (final t in leaveTypes) t: TextEditingController(text: '${p[t] ?? 0}')});
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    }
  }

  Future<void> _save() async {
    try {
      await ref.read(leaveApiProvider).savePolicy({for (final e in _fields!.entries) e.key: int.tryParse(e.value.text) ?? 0});
      if (mounted) AppToast.show(context, 'Leave days saved.', kind: ToastKind.success);
    } on ApiException catch (e) {
      if (mounted) AppToast.show(context, e.message, kind: ToastKind.error);
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_error != null) return ErrorView(message: _error!, onRetry: _load);
    final f = _fields;
    if (f == null) return const SkeletonList(rows: 3);
    return ListView(
      children: [
        SectionCard(
          title: 'Yearly leave days',
          subtitle: 'Each employee gets this many days of each type per year.',
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              for (final t in leaveTypes)
                Padding(
                  padding: const EdgeInsets.only(bottom: 12),
                  child: SizedBox(width: 260, child: TextField(controller: f[t], keyboardType: TextInputType.number, decoration: InputDecoration(labelText: '${leaveTypeLabel(t)} leave (days)'))),
                ),
              FilledButton(onPressed: _save, child: const Text('Save')),
            ],
          ),
        ),
      ],
    );
  }
}
