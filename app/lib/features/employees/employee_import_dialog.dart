import 'package:material_ui/material_ui.dart';
import 'package:file_picker/file_picker.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/permissions.dart';
import '../../core/theme.dart';
import '../../shared/save_file.dart';
import '../../shared/widgets.dart';
import '../auth/auth_controller.dart';
import 'employees_api.dart';

/// Import employees from CSV or Excel: pick a file, see every row checked, then import (nothing saves while a row has an error).
class EmployeeImportDialog extends ConsumerStatefulWidget {
  const EmployeeImportDialog({super.key});

  @override
  ConsumerState<EmployeeImportDialog> createState() => _EmployeeImportDialogState();
}

class _EmployeeImportDialogState extends ConsumerState<EmployeeImportDialog> {
  String? _fileName;
  List<int>? _bytes;
  ImportResult? _check;
  String? _error;
  bool _busy = false;
  bool _invite = false;
  ImportResult? _done;

  Future<void> _template() async {
    try {
      saveFile('dempo-employees-template.csv', await ref.read(employeesApiProvider).importTemplate(), mime: 'text/csv');
    } on ApiException catch (e) {
      setState(() => _error = e.message);
    }
  }

  Future<void> _pick() async {
    final picked = await FilePicker.pickFiles(type: FileType.custom, allowedExtensions: ['csv', 'xlsx']);
    final file = picked.firstOrNull;
    if (file == null) return;
    final bytes = await file.readAsBytes();
    setState(() {
      _fileName = file.name;
      _bytes = bytes;
      _check = null;
      _error = null;
      _busy = true;
    });
    try {
      final r = await ref.read(employeesApiProvider).importFile(file.name, bytes, dryRun: true);
      if (mounted) setState(() => _check = r);
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _import() async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final r = await ref.read(employeesApiProvider).importFile(_fileName!, _bytes!, dryRun: false, invite: _invite);
      if (mounted) setState(() => _done = r);
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final me = ref.watch(currentUserProvider);
    final canInvite = me.canAny([Perm.usersManage, Perm.usersCreateEmployee]);
    final check = _check;
    final done = _done;
    return AlertDialog(
      title: const Text('Import employees'),
      content: SizedBox(
        width: 640,
        child: done != null
            ? EmptyState(
                compact: true,
                icon: Icons.check_circle_rounded,
                color: AppColors.accent,
                title: '${done.created} employees imported',
                message: done.invited > 0 ? '${done.invited} accounts were created and a set-password email was sent to each.' : 'You can add accounts later from Accounts & access.',
              )
            : Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('Use a .csv or .xlsx file. The first row holds the column names; name, email and branch are required.', style: TextStyle(color: c.textSecondary)),
                  const SizedBox(height: 12),
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: [
                      OutlinedButton.icon(onPressed: _template, icon: const Icon(Icons.download_outlined, size: 18), label: const Text('Download sample file')),
                      FilledButton.icon(onPressed: _busy ? null : _pick, icon: const Icon(Icons.upload_file_outlined, size: 18), label: Text(_fileName ?? 'Choose file')),
                    ],
                  ),
                  if (_busy) const Padding(padding: EdgeInsets.only(top: 16), child: LinearProgressIndicator()),
                  if (_error != null)
                    Padding(padding: const EdgeInsets.only(top: 14), child: Text(_error!, style: const TextStyle(color: AppColors.danger))),
                  if (check != null) ...[
                    const SizedBox(height: 16),
                    Wrap(
                      spacing: 8,
                      children: [
                        AppBadge('${check.total} rows', color: AppColors.info),
                        AppBadge('${check.valid} ready', color: AppColors.accent),
                        if (check.errors > 0) AppBadge('${check.errors} with errors', color: AppColors.danger),
                      ],
                    ),
                    const SizedBox(height: 10),
                    ConstrainedBox(
                      constraints: const BoxConstraints(maxHeight: 280),
                      child: ListView(
                        shrinkWrap: true,
                        children: [
                          for (final r in check.rows)
                            ListTile(
                              dense: true,
                              contentPadding: EdgeInsets.zero,
                              leading: Icon(r.ok ? Icons.check_circle_outline : Icons.error_outline, color: r.ok ? AppColors.accent : AppColors.danger),
                              title: Text('Row ${r.row}: ${r.name ?? '(no name)'}  ·  ${r.email ?? ''}'),
                              subtitle: r.ok ? Text(r.branch ?? '') : Text(r.errors.join('\n'), style: const TextStyle(color: AppColors.danger)),
                            ),
                        ],
                      ),
                    ),
                    if (canInvite && check.errors == 0)
                      CheckboxListTile(
                        value: _invite,
                        onChanged: (v) => setState(() => _invite = v ?? false),
                        contentPadding: EdgeInsets.zero,
                        controlAffinity: ListTileControlAffinity.leading,
                        title: const Text('Also create an account for each person and email a set-password link'),
                      ),
                  ],
                ],
              ),
      ),
      actions: done != null
          ? [FilledButton(onPressed: () => Navigator.of(context).pop(true), child: const Text('Done'))]
          : [
              TextButton(onPressed: _busy ? null : () => Navigator.of(context).pop(false), child: const Text('Cancel')),
              FilledButton(
                onPressed: _busy || check == null || check.errors > 0 || check.valid == 0 ? null : _import,
                child: Text(check == null ? 'Import' : 'Import ${check.valid} employees'),
              ),
            ],
    );
  }
}
