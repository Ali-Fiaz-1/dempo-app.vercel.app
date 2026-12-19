import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';

import '../../core/api_client.dart';
import '../../core/models.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import '../branches/branches_api.dart';
import 'employees_api.dart';

/// Add or edit an employee (EMPL-02, EMPL-03, EMPL-04). Department and shift follow the chosen branch.
class EmployeeFormDialog extends ConsumerStatefulWidget {
  const EmployeeFormDialog({super.key, this.employee, this.shiftId});

  final Employee? employee;
  final String? shiftId;

  @override
  ConsumerState<EmployeeFormDialog> createState() => _EmployeeFormDialogState();
}

class _EmployeeFormDialogState extends ConsumerState<EmployeeFormDialog> {
  final _formKey = GlobalKey<FormState>();
  late final _name = TextEditingController(text: widget.employee?.fullName);
  late final _email = TextEditingController(text: widget.employee?.email);
  late final _phone = TextEditingController(text: widget.employee?.phone);
  late final _position = TextEditingController(text: widget.employee?.position);
  late final _cnic = TextEditingController(text: (widget.employee?.cnic ?? '').contains('*') ? '' : widget.employee?.cnic);
  late final _address = TextEditingController(text: widget.employee?.address);
  late final _salary = TextEditingController(text: widget.employee?.monthlySalary?.toString());
  late String? _branch = widget.employee?.branch.id;
  late String? _department = widget.employee?.department?.id;
  late String? _shift = widget.shiftId;
  late String? _gender = widget.employee?.gender;
  late String _status = widget.employee?.status ?? 'active';
  late DateTime? _joined = widget.employee?.joiningDate;
  late DateTime? _born = widget.employee?.dateOfBirth;
  List<Branch> _branches = const [];
  List<Department> _departments = const [];
  List<NamedRef> _shifts = const [];
  bool _saving = false;
  String? _error;

  static final _date = DateFormat('d MMM yyyy');

  @override
  void initState() {
    super.initState();
    _loadBranches();
    if (_branch != null) _loadBranchData(_branch!);
  }

  @override
  void dispose() {
    for (final c in [_name, _email, _phone, _position, _cnic, _address, _salary]) {
      c.dispose();
    }
    super.dispose();
  }

  Future<void> _loadBranches() async {
    final list = await ref.read(branchesApiProvider).list();
    if (mounted) setState(() => _branches = list.where((b) => b.status == 'active' || b.id == _branch).toList());
  }

  Future<void> _loadBranchData(String branchId) async {
    final results = await Future.wait([ref.read(branchesApiProvider).departments(branchId: branchId), ref.read(employeesApiProvider).shifts(branchId)]);
    if (!mounted) return;
    setState(() {
      _departments = results[0] as List<Department>;
      _shifts = results[1] as List<NamedRef>;
      if (!_departments.any((d) => d.id == _department)) _department = null;
      if (!_shifts.any((s) => s.id == _shift)) _shift = null;
    });
  }

  Future<void> _pickDate(bool joined) async {
    final now = DateTime.now();
    final picked = await showDatePicker(
      context: context,
      initialDate: (joined ? _joined : _born) ?? (joined ? now : DateTime(now.year - 25)),
      firstDate: DateTime(1950),
      lastDate: joined ? DateTime(now.year + 1) : now,
    );
    if (picked != null) setState(() => joined ? _joined = picked : _born = picked);
  }

  String? _iso(DateTime? d) => d == null ? null : DateFormat('yyyy-MM-dd').format(d);

  Future<void> _save() async {
    if (!_formKey.currentState!.validate()) return;
    setState(() {
      _saving = true;
      _error = null;
    });
    String? blank(TextEditingController c) => c.text.trim().isEmpty ? null : c.text.trim();
    final body = {
      'full_name': _name.text.trim(),
      'email': _email.text.trim(),
      'phone': blank(_phone),
      'gender': _gender,
      'date_of_birth': _iso(_born),
      'address': blank(_address),
      'branch_id': _branch,
      'department_id': _department,
      'shift_id': _shift,
      'position': blank(_position),
      'joining_date': _iso(_joined),
      'status': _status,
      'monthly_salary': blank(_salary),
      if (blank(_cnic) != null) 'cnic': blank(_cnic),
    };
    try {
      final api = ref.read(employeesApiProvider);
      if (widget.employee == null) {
        await api.create(body);
      } else {
        await api.update(widget.employee!.id, body);
      }
      if (mounted) {
        Navigator.of(context).pop(true);
        AppToast.show(context, widget.employee == null ? 'Employee added.' : 'Changes saved.', kind: ToastKind.success);
      }
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  Widget _dateField(String label, DateTime? value, bool joined) => InkWell(
        onTap: () => _pickDate(joined),
        child: InputDecorator(
          decoration: InputDecoration(labelText: label, suffixIcon: const Icon(Icons.calendar_today_outlined, size: 18)),
          child: Text(value == null ? 'Not set' : _date.format(value), style: TextStyle(color: value == null ? context.colors.textMuted : null)),
        ),
      );

  @override
  Widget build(BuildContext context) {
    final editing = widget.employee != null;
    Widget two(Widget a, Widget b) => LayoutBuilder(
          builder: (_, box) => box.maxWidth > 420
              ? Row(crossAxisAlignment: CrossAxisAlignment.start, children: [Expanded(child: a), const SizedBox(width: 12), Expanded(child: b)])
              : Column(children: [a, const SizedBox(height: 14), b]),
        );
    return AlertDialog(
      title: Text(editing ? 'Edit employee' : 'Add employee'),
      content: SizedBox(
        width: 640,
        child: Form(
          key: _formKey,
          child: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                if (_error != null)
                  Container(
                    width: double.infinity,
                    margin: const EdgeInsets.only(bottom: 14),
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(color: AppColors.danger.withValues(alpha: 0.10), borderRadius: BorderRadius.circular(AppRadius.md)),
                    child: Text(_error!, style: const TextStyle(color: AppColors.danger)),
                  ),
                two(
                  TextFormField(controller: _name, decoration: const InputDecoration(labelText: 'Full name'), validator: (v) => (v ?? '').trim().length < 2 ? 'Enter a name.' : null),
                  TextFormField(
                    controller: _email,
                    keyboardType: TextInputType.emailAddress,
                    decoration: const InputDecoration(labelText: 'Email'),
                    validator: (v) => RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$').hasMatch((v ?? '').trim()) ? null : 'Enter a valid email.',
                  ),
                ),
                const SizedBox(height: 14),
                two(
                  TextFormField(controller: _phone, keyboardType: TextInputType.phone, decoration: const InputDecoration(labelText: 'Mobile number', hintText: '+92 300 1234567')),
                  TextFormField(controller: _position, decoration: const InputDecoration(labelText: 'Position')),
                ),
                const SizedBox(height: 14),
                TextFormField(
                  controller: _salary,
                  keyboardType: const TextInputType.numberWithOptions(decimal: true),
                  decoration: const InputDecoration(labelText: 'Monthly salary (Rs)', helperText: 'Seen only by this person, HR and the Super Admin. Used for My Wallet.'),
                  validator: (v) => (v ?? '').trim().isEmpty || num.tryParse(v!.trim()) != null ? null : 'Enter a number.',
                ),
                const SizedBox(height: 14),
                two(
                  DropdownButtonFormField<String>(
                    initialValue: _branches.any((b) => b.id == _branch) ? _branch : null,
                    decoration: const InputDecoration(labelText: 'Branch'),
                    items: [for (final b in _branches) DropdownMenuItem(value: b.id, child: Text(b.name))],
                    onChanged: (v) {
                      setState(() {
                        _branch = v;
                        _department = null;
                        _shift = null;
                      });
                      if (v != null) _loadBranchData(v);
                    },
                    validator: (v) => v == null ? 'Choose a branch.' : null,
                  ),
                  DropdownButtonFormField<String?>(
                    initialValue: _departments.any((d) => d.id == _department) ? _department : null,
                    decoration: const InputDecoration(labelText: 'Department'),
                    items: [const DropdownMenuItem(value: null, child: Text('None')), for (final d in _departments) DropdownMenuItem(value: d.id, child: Text(d.name))],
                    onChanged: (v) => setState(() => _department = v),
                  ),
                ),
                const SizedBox(height: 14),
                two(
                  DropdownButtonFormField<String?>(
                    initialValue: _shifts.any((s) => s.id == _shift) ? _shift : null,
                    decoration: const InputDecoration(labelText: 'Shift'),
                    items: [const DropdownMenuItem(value: null, child: Text('Branch default')), for (final s in _shifts) DropdownMenuItem(value: s.id, child: Text(s.name))],
                    onChanged: (v) => setState(() => _shift = v),
                  ),
                  DropdownButtonFormField<String>(
                    initialValue: _status,
                    decoration: const InputDecoration(labelText: 'Status'),
                    items: const [
                      DropdownMenuItem(value: 'active', child: Text('Active')),
                      DropdownMenuItem(value: 'on_leave', child: Text('On leave')),
                      DropdownMenuItem(value: 'inactive', child: Text('Inactive')),
                    ],
                    onChanged: (v) => setState(() => _status = v ?? _status),
                  ),
                ),
                const SizedBox(height: 14),
                two(_dateField('Joining date', _joined, true), _dateField('Date of birth', _born, false)),
                const SizedBox(height: 14),
                two(
                  DropdownButtonFormField<String?>(
                    initialValue: _gender,
                    decoration: const InputDecoration(labelText: 'Gender'),
                    items: const [
                      DropdownMenuItem(value: null, child: Text('Not set')),
                      DropdownMenuItem(value: 'male', child: Text('Male')),
                      DropdownMenuItem(value: 'female', child: Text('Female')),
                      DropdownMenuItem(value: 'other', child: Text('Other')),
                    ],
                    onChanged: (v) => setState(() => _gender = v),
                  ),
                  TextFormField(
                    controller: _cnic,
                    decoration: InputDecoration(labelText: 'CNIC', hintText: '35202-1234567-1', helperText: editing ? 'Leave empty to keep the saved one' : 'Stored encrypted'),
                  ),
                ),
                const SizedBox(height: 14),
                TextFormField(controller: _address, maxLines: 2, decoration: const InputDecoration(labelText: 'Address')),
              ],
            ),
          ),
        ),
      ),
      actions: [
        TextButton(onPressed: _saving ? null : () => Navigator.of(context).pop(false), child: const Text('Cancel')),
        FilledButton(onPressed: _saving ? null : _save, child: Text(editing ? 'Save changes' : 'Add employee')),
      ],
    );
  }
}
