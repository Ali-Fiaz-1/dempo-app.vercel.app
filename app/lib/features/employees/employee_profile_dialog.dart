import 'package:material_ui/material_ui.dart';
import 'package:file_picker/file_picker.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';

import '../../core/api_client.dart';
import '../../core/models.dart';
import '../../core/permissions.dart';
import '../../core/theme.dart';
import '../../shared/photo_picker.dart';
import '../../shared/save_file.dart';
import '../../shared/widgets.dart';
import '../auth/auth_controller.dart';
import 'employee_form_dialog.dart';
import 'employees_api.dart';

final _dateFormat = DateFormat('d MMM yyyy');

/// Employee profile with tabs: details, and documents (EMPL-03, EMPL-05).
class EmployeeProfileDialog extends ConsumerStatefulWidget {
  const EmployeeProfileDialog({super.key, required this.employeeId});

  final String employeeId;

  @override
  ConsumerState<EmployeeProfileDialog> createState() => _EmployeeProfileDialogState();
}

class _EmployeeProfileDialogState extends ConsumerState<EmployeeProfileDialog> {
  Employee? _employee;
  String? _error;
  bool _changed = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final e = await ref.read(employeesApiProvider).get(widget.employeeId);
      if (mounted) setState(() => _employee = e);
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    }
  }

  Future<void> _photo(String action) async {
    try {
      final api = ref.read(employeesApiProvider);
      final updated = action == 'remove' ? await api.removePhoto(widget.employeeId) : await _choose(api);
      if (updated == null || !mounted) return;
      _changed = true;
      setState(() => _employee = updated);
      showMessage(context, action == 'remove' ? 'Photo removed.' : 'Photo saved.');
    } on FormatException catch (e) {
      if (mounted) showMessage(context, e.message, error: true);
    } on ApiException catch (e) {
      if (mounted) showMessage(context, e.message, error: true);
    }
  }

  Future<Employee?> _choose(EmployeesApi api) async {
    final url = await pickPhoto();
    return url == null ? null : api.setPhoto(widget.employeeId, url);
  }

  Future<void> _exportData() async {
    try {
      final e = _employee!;
      final bytes = await ref.read(employeesApiProvider).exportData(e.id);
      saveFile('dempo-data-${e.code}.json', bytes, mime: 'application/json');
      if (mounted) showMessage(context, 'Data file downloaded.');
    } on ApiException catch (e) {
      if (mounted) showMessage(context, e.message, error: true);
    }
  }

  Future<void> _erase() async {
    final e = _employee!;
    final code = TextEditingController();
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text('Erase ${e.fullName}?'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text('This removes the name, email, phone, CNIC, address, photo, documents, face data, posture records, alerts and notifications, and closes the account. '
                'Attendance, leave and score numbers stay under "Former employee". This cannot be undone. The person must be deactivated first.'),
            const SizedBox(height: 12),
            TextField(controller: code, autofocus: true, decoration: InputDecoration(labelText: 'Type ${e.code} to confirm')),
          ],
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
          FilledButton(style: FilledButton.styleFrom(backgroundColor: AppColors.danger), onPressed: () => Navigator.pop(ctx, true), child: const Text('Erase')),
        ],
      ),
    );
    final typed = code.text.trim();
    code.dispose();
    if (ok != true) return;
    try {
      await ref.read(employeesApiProvider).erase(e.id, typed);
      _changed = true;
      if (mounted) {
        showMessage(context, 'Personal data erased.');
        Navigator.of(context).pop(true);
      }
    } on ApiException catch (err) {
      if (mounted) showMessage(context, err.message, error: true);
    }
  }

  Future<void> _edit() async {
    final e = _employee!;
    final saved = await showDialog<bool>(context: context, builder: (_) => EmployeeFormDialog(employee: e, shiftId: e.shift?.id));
    if (saved == true) {
      _changed = true;
      _load();
    }
  }

  @override
  Widget build(BuildContext context) {
    final me = ref.watch(currentUserProvider);
    final canEdit = me.can(Perm.employeesManage);
    final e = _employee;
    return Dialog(
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 640, maxHeight: 640),
        child: _error != null
            ? Padding(padding: const EdgeInsets.all(24), child: ErrorView(message: _error!, onRetry: _load))
            : e == null
                ? const SizedBox(height: 260, child: Padding(padding: EdgeInsets.all(24), child: SkeletonList(rows: 4)))
                : DefaultTabController(
                    length: 2,
                    child: Column(
                      children: [
                        Padding(
                          padding: const EdgeInsets.fromLTRB(24, 24, 24, 8),
                          child: Row(
                            children: [
                              AppAvatar(name: e.fullName, url: e.photoUrl, size: 64),
                              const SizedBox(width: 16),
                              Expanded(
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Text(e.fullName, style: context.text.titleLarge?.copyWith(fontWeight: FontWeight.w700)),
                                    Text('${e.code} · ${e.position ?? '—'}', style: TextStyle(color: context.colors.textSecondary)),
                                    const SizedBox(height: 6),
                                    StatusChip(e.status),
                                  ],
                                ),
                              ),
                              if (canEdit)
                                PopupMenuButton<String>(
                                  tooltip: 'Change the photo',
                                  icon: const Icon(Icons.photo_camera_outlined),
                                  onSelected: _photo,
                                  itemBuilder: (_) => [
                                    const PopupMenuItem(value: 'choose', child: Text('Choose a photo')),
                                    if (e.photoUrl != null) const PopupMenuItem(value: 'remove', child: Text('Remove the photo')),
                                  ],
                                ),
                              if (canEdit)
                                PopupMenuButton<String>(
                                  tooltip: 'Data',
                                  icon: const Icon(Icons.shield_outlined),
                                  onSelected: (v) => v == 'export' ? _exportData() : _erase(),
                                  itemBuilder: (_) => const [
                                    PopupMenuItem(value: 'export', child: Text('Download all data (JSON)')),
                                    PopupMenuItem(value: 'erase', child: Text('Erase personal data…')),
                                  ],
                                ),
                              if (canEdit) OutlinedButton.icon(onPressed: _edit, icon: const Icon(Icons.edit_outlined, size: 18), label: const Text('Edit')),
                              IconButton(tooltip: 'Close', onPressed: () => Navigator.of(context).pop(_changed), icon: const Icon(Icons.close)),
                            ],
                          ),
                        ),
                        const TabBar(tabs: [Tab(text: 'Details'), Tab(text: 'Documents')]),
                        Expanded(
                          child: TabBarView(children: [_Details(employee: e), _Documents(employee: e, canManage: canEdit)]),
                        ),
                      ],
                    ),
                  ),
      ),
    );
  }
}

class _Details extends StatelessWidget {
  const _Details({required this.employee});

  final Employee employee;

  @override
  Widget build(BuildContext context) {
    final e = employee;
    String? date(DateTime? d) => d == null ? null : _dateFormat.format(d);
    String? cap(String? s) => s == null || s.isEmpty ? s : s[0].toUpperCase() + s.substring(1);
    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        InfoRow(label: 'Email', value: e.email, icon: Icons.mail_outline),
        InfoRow(label: 'Mobile number', value: e.phone, icon: Icons.phone_outlined),
        InfoRow(label: 'Branch', value: e.branch.name, icon: Icons.apartment_outlined),
        InfoRow(label: 'Department', value: e.department?.name, icon: Icons.workspaces_outline),
        InfoRow(label: 'Shift', value: e.shift?.name ?? 'Branch default', icon: Icons.schedule_outlined),
        InfoRow(label: 'Joined', value: date(e.joiningDate), icon: Icons.event_outlined),
        InfoRow(label: 'Gender', value: cap(e.gender), icon: Icons.wc_outlined),
        InfoRow(label: 'Date of birth', value: date(e.dateOfBirth), icon: Icons.cake_outlined),
        InfoRow(label: 'CNIC', value: e.cnic, icon: Icons.badge_outlined),
        InfoRow(label: 'Address', value: e.address, icon: Icons.place_outlined),
      ],
    );
  }
}

class _Documents extends ConsumerStatefulWidget {
  const _Documents({required this.employee, required this.canManage});

  final Employee employee;
  final bool canManage;

  @override
  ConsumerState<_Documents> createState() => _DocumentsState();
}

class _DocumentsState extends ConsumerState<_Documents> {
  List<EmployeeDocument>? _docs;
  String? _error;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final d = await ref.read(employeesApiProvider).documents(widget.employee.id);
      if (mounted) setState(() => _docs = d);
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    }
  }

  Future<void> _upload() async {
    final picked = await FilePicker.pickFiles(type: FileType.custom, allowedExtensions: ['pdf', 'jpg', 'jpeg', 'png']);
    final file = picked.firstOrNull;
    if (file == null || !mounted) return;
    final bytes = await file.readAsBytes();
    if (!mounted) return;
    final title = TextEditingController(text: file.name.replaceFirst(RegExp(r'\.[^.]+$'), ''));
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Upload document'),
        content: TextField(controller: title, autofocus: true, decoration: const InputDecoration(labelText: 'Title', helperText: 'PDF, JPG or PNG, up to 10 MB')),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Upload')),
        ],
      ),
    );
    final name = title.text.trim();
    title.dispose();
    if (ok != true || !mounted) return;
    setState(() => _busy = true);
    try {
      await ref.read(employeesApiProvider).uploadDocument(widget.employee.id, file.name, bytes, name);
      if (mounted) AppToast.show(context, 'Document uploaded.', kind: ToastKind.success);
      await _load();
    } on ApiException catch (e) {
      if (mounted) AppToast.show(context, e.message, kind: ToastKind.error);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _download(EmployeeDocument d) async {
    try {
      final bytes = await ref.read(employeesApiProvider).downloadDocument(widget.employee.id, d.id);
      saveFile(d.filename, bytes);
    } on ApiException catch (e) {
      if (mounted) AppToast.show(context, e.message, kind: ToastKind.error);
    }
  }

  Future<void> _delete(EmployeeDocument d) async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Delete this document?'),
        content: Text('"${d.title}" will be removed for good.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Keep')),
          FilledButton(style: FilledButton.styleFrom(backgroundColor: AppColors.danger), onPressed: () => Navigator.pop(ctx, true), child: const Text('Delete')),
        ],
      ),
    );
    if (ok != true) return;
    try {
      await ref.read(employeesApiProvider).deleteDocument(widget.employee.id, d.id);
      await _load();
    } on ApiException catch (e) {
      if (mounted) AppToast.show(context, e.message, kind: ToastKind.error);
    }
  }

  static String _size(int b) => b < 1024 * 1024 ? '${(b / 1024).ceil()} KB' : '${(b / 1024 / 1024).toStringAsFixed(1)} MB';

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    if (_error != null) return Padding(padding: const EdgeInsets.all(24), child: ErrorView(message: _error!, onRetry: _load));
    final docs = _docs;
    if (docs == null) return const Padding(padding: EdgeInsets.all(24), child: SkeletonList(rows: 3));
    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        if (widget.canManage)
          Align(
            alignment: Alignment.centerLeft,
            child: FilledButton.icon(onPressed: _busy ? null : _upload, icon: const Icon(Icons.upload_file_outlined, size: 18), label: const Text('Upload document')),
          ),
        const SizedBox(height: 12),
        if (docs.isEmpty)
          const EmptyState(compact: true, icon: Icons.folder_open_outlined, title: 'No documents yet', message: 'CNIC copy, contract, certificates and similar files go here.')
        else
          for (final d in docs)
            ListTile(
              contentPadding: EdgeInsets.zero,
              leading: Icon(d.filename.toLowerCase().endsWith('.pdf') ? Icons.picture_as_pdf_outlined : Icons.image_outlined, color: AppColors.primary),
              title: Text(d.title, style: const TextStyle(fontWeight: FontWeight.w600)),
              subtitle: Text(
                '${_size(d.sizeBytes)} · ${d.createdAt == null ? '' : _dateFormat.format(d.createdAt!.toLocal())}${d.uploadedBy == null ? '' : ' · ${d.uploadedBy}'}',
                style: TextStyle(color: c.textMuted),
              ),
              trailing: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  IconButton(tooltip: 'Download', onPressed: () => _download(d), icon: const Icon(Icons.download_outlined)),
                  if (widget.canManage) IconButton(tooltip: 'Delete', onPressed: () => _delete(d), icon: const Icon(Icons.delete_outline, color: AppColors.danger)),
                ],
              ),
            ),
      ],
    );
  }
}
