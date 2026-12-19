import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/models.dart';
import '../../core/theme.dart';
import 'branches_api.dart';

/// Add or edit a branch (BRCH-01, BRCH-03). Only the Super Admin sees this.
class BranchFormDialog extends ConsumerStatefulWidget {
  const BranchFormDialog({super.key, this.branch});

  final Branch? branch;

  @override
  ConsumerState<BranchFormDialog> createState() => _BranchFormDialogState();
}

class _BranchFormDialogState extends ConsumerState<BranchFormDialog> {
  final _formKey = GlobalKey<FormState>();
  late final _name = TextEditingController(text: widget.branch?.name);
  late final _code = TextEditingController(text: widget.branch?.code);
  late final _city = TextEditingController(text: widget.branch?.city);
  late final _address = TextEditingController(text: widget.branch?.address);
  late final _phone = TextEditingController(text: widget.branch?.phone);
  late String _faceMode = widget.branch?.faceMode ?? 'button';
  late final _networks = TextEditingController(text: widget.branch?.officeNetworks.join(', '));
  late TimeOfDay _start = _parse(widget.branch?.workStart ?? '09:00');
  late TimeOfDay _end = _parse(widget.branch?.workEnd ?? '18:00');
  late final Set<int> _days = {...(widget.branch?.workingDays ?? const [0, 1, 2, 3, 4, 5])};
  bool _saving = false;
  String? _error;

  static const _dayNames = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

  static TimeOfDay _parse(String hhmm) {
    final parts = hhmm.split(':');
    return TimeOfDay(hour: int.parse(parts[0]), minute: int.parse(parts[1]));
  }

  static String _format(TimeOfDay t) => '${t.hour.toString().padLeft(2, '0')}:${t.minute.toString().padLeft(2, '0')}';

  @override
  void dispose() {
    for (final c in [_name, _code, _city, _address, _phone, _networks]) {
      c.dispose();
    }
    super.dispose();
  }

  Future<void> _pickTime(bool start) async {
    final picked = await showTimePicker(context: context, initialTime: start ? _start : _end);
    if (picked != null) setState(() => start ? _start = picked : _end = picked);
  }

  Future<void> _save() async {
    if (!_formKey.currentState!.validate()) return;
    if (_days.isEmpty) {
      setState(() => _error = 'Select at least one working day.');
      return;
    }
    setState(() {
      _saving = true;
      _error = null;
    });
    final body = {
      'name': _name.text.trim(),
      'code': _code.text.trim(),
      'city': _city.text.trim(),
      'address': _address.text.trim().isEmpty ? null : _address.text.trim(),
      'phone': _phone.text.trim().isEmpty ? null : _phone.text.trim(),
      'work_start': '${_format(_start)}:00',
      'work_end': '${_format(_end)}:00',
      'working_days': _days.toList()..sort(),
      'office_networks': _networks.text.split(RegExp(r'[,\s]+')).where((e) => e.isNotEmpty).toList(),
      'face_mode': _faceMode,
    };
    try {
      final api = ref.read(branchesApiProvider);
      final saved = widget.branch == null ? await api.create(body) : await api.update(widget.branch!.id, body);
      if (mounted) Navigator.pop(context, saved);
    } catch (error) {
      if (mounted) setState(() => _error = friendlyError(error));
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  String? _required(String? value, {int min = 2}) =>
      value == null || value.trim().length < min ? 'At least $min characters.' : null;

  @override
  Widget build(BuildContext context) {
    final editing = widget.branch != null;
    return AlertDialog(
      title: Text(editing ? 'Edit branch' : 'Add branch'),
      content: SizedBox(
        width: 520,
        child: Form(
          key: _formKey,
          child: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                if (_error != null)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 12),
                    child: Text(_error!, style: const TextStyle(color: AppColors.danger)),
                  ),
                TextFormField(controller: _name, decoration: const InputDecoration(labelText: 'Branch name *'), validator: _required),
                const SizedBox(height: 12),
                Row(
                  children: [
                    Expanded(
                      child: TextFormField(
                        controller: _code,
                        textCapitalization: TextCapitalization.characters,
                        decoration: const InputDecoration(labelText: 'Code *', hintText: 'e.g. LHR'),
                        validator: (v) {
                          if (v == null || v.trim().length < 2 || v.trim().length > 10) return '2 to 10 characters.';
                          if (!RegExp(r'^[A-Za-z0-9-]+$').hasMatch(v.trim())) return 'Letters, digits and - only.';
                          return null;
                        },
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(child: TextFormField(controller: _city, decoration: const InputDecoration(labelText: 'City *'), validator: _required)),
                  ],
                ),
                const SizedBox(height: 12),
                TextFormField(controller: _address, decoration: const InputDecoration(labelText: 'Address'), maxLines: 2),
                const SizedBox(height: 12),
                TextFormField(controller: _phone, decoration: const InputDecoration(labelText: 'Mobile number')),
                const SizedBox(height: 12),
                TextFormField(
                  controller: _networks,
                  decoration: const InputDecoration(
                    labelText: 'Office network (optional)',
                    hintText: '203.0.113.0/24, 198.51.100.7',
                    helperText: 'If set, employees can check in and out only from these IP addresses',
                    helperMaxLines: 2,
                  ),
                ),
                const SizedBox(height: 12),
                DropdownButtonFormField<String>(
                  initialValue: _faceMode,
                  decoration: const InputDecoration(labelText: 'Check-in method', helperText: 'Face needs each employee to register their face first', helperMaxLines: 2),
                  items: const [
                    DropdownMenuItem(value: 'button', child: Text('Button only')),
                    DropdownMenuItem(value: 'face_or_button', child: Text('Face or button')),
                    DropdownMenuItem(value: 'face', child: Text('Face only')),
                  ],
                  onChanged: (v) => setState(() => _faceMode = v ?? 'button'),
                ),
                const SizedBox(height: 16),
                Text('Working hours', style: TextStyle(color: context.colors.textSecondary)),
                const SizedBox(height: 8),
                Row(
                  children: [
                    Expanded(
                      child: OutlinedButton.icon(
                        onPressed: () => _pickTime(true),
                        icon: const Icon(Icons.login, size: 18),
                        label: Text('Start ${_format(_start)}'),
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: OutlinedButton.icon(
                        onPressed: () => _pickTime(false),
                        icon: const Icon(Icons.logout, size: 18),
                        label: Text('End ${_format(_end)}'),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 16),
                Text('Working days', style: TextStyle(color: context.colors.textSecondary)),
                const SizedBox(height: 8),
                Wrap(
                  spacing: 6,
                  runSpacing: 6,
                  children: [
                    for (var d = 0; d < 7; d++)
                      FilterChip(
                        label: Text(_dayNames[d]),
                        selected: _days.contains(d),
                        onSelected: (on) => setState(() => on ? _days.add(d) : _days.remove(d)),
                      ),
                  ],
                ),
              ],
            ),
          ),
        ),
      ),
      actions: [
        TextButton(onPressed: _saving ? null : () => Navigator.pop(context), child: const Text('Cancel')),
        FilledButton(
          onPressed: _saving ? null : _save,
          child: _saving
              ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
              : Text(editing ? 'Save' : 'Create'),
        ),
      ],
    );
  }
}
