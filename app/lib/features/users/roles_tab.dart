import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import 'users_api.dart';

/// AUTH-10: the Super Admin chooses what each role can do. The Super Admin role is fixed.
class RolesTab extends ConsumerStatefulWidget {
  const RolesTab({super.key});

  @override
  ConsumerState<RolesTab> createState() => _RolesTabState();
}

class _RolesTabState extends ConsumerState<RolesTab> {
  List<RoleDetail>? _roles;
  List<PermissionGroup> _groups = const [];
  String? _error;
  RoleDetail? _selected;
  Set<String> _draft = {};
  String _scope = 'self';
  bool _saving = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final api = ref.read(usersApiProvider);
      final roles = await api.roles();
      final groups = _groups.isEmpty ? await api.permissionGroups() : _groups;
      if (!mounted) return;
      setState(() {
        _roles = roles;
        _groups = groups;
        _error = null;
        _pick(roles.firstWhere((r) => r.key == _selected?.key, orElse: () => roles.first));
      });
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    }
  }

  void _pick(RoleDetail r) {
    _selected = r;
    _draft = {...r.permissions};
    _scope = r.scope;
  }

  bool get _locked => _selected?.key == 'super_admin';
  bool get _dirty =>
      _selected != null &&
      (_draft.length != _selected!.permissions.length || !_draft.containsAll(_selected!.permissions) || _scope != _selected!.scope);

  Future<void> _save() async {
    setState(() => _saving = true);
    try {
      await ref.read(usersApiProvider).updateRole(_selected!.id, {'permissions': _draft.toList()..sort(), 'scope': _scope});
      if (mounted) AppToast.show(context, 'Saved. People with this role get the change at their next sign-in.', kind: ToastKind.success);
      await _load();
    } on ApiException catch (e) {
      if (mounted) AppToast.show(context, e.message, kind: ToastKind.error);
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  Future<void> _newRole() async {
    final name = TextEditingController();
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('New role'),
        content: TextField(controller: name, autofocus: true, decoration: const InputDecoration(labelText: 'Role name')),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Create')),
        ],
      ),
    );
    final text = name.text.trim();
    name.dispose();
    if (ok != true || text.length < 2) return;
    try {
      await ref.read(usersApiProvider).createRole({'name': text, 'scope': 'self', 'permissions': <String>[]});
      await _load();
    } on ApiException catch (e) {
      if (mounted) AppToast.show(context, e.message, kind: ToastKind.error);
    }
  }

  Future<void> _delete() async {
    try {
      await ref.read(usersApiProvider).deleteRole(_selected!.id);
      _selected = null;
      await _load();
    } on ApiException catch (e) {
      if (mounted) AppToast.show(context, e.message, kind: ToastKind.error);
    }
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    if (_error != null) return ErrorView(message: _error!, onRetry: _load);
    if (_roles == null) return const SkeletonList();
    final sel = _selected!;
    final list = Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        for (final r in _roles!)
          ListTile(
            selected: r.id == sel.id,
            selectedTileColor: AppColors.primary.withValues(alpha: 0.12),
            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppRadius.md)),
            title: Text(r.name, style: const TextStyle(fontWeight: FontWeight.w600)),
            subtitle: Text('${r.userCount} ${r.userCount == 1 ? 'person' : 'people'}${r.isSystem ? '' : ' · custom'}'),
            onTap: () => setState(() => _pick(r)),
          ),
        const SizedBox(height: 8),
        OutlinedButton.icon(onPressed: _newRole, icon: const Icon(Icons.add, size: 18), label: const Text('New role')),
      ],
    );
    final editor = Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            Expanded(child: Text(sel.name, style: context.text.titleLarge?.copyWith(fontWeight: FontWeight.w700))),
            if (!sel.isSystem && sel.userCount == 0)
              TextButton(onPressed: _delete, child: const Text('Delete role', style: TextStyle(color: AppColors.danger))),
            const SizedBox(width: 8),
            FilledButton(onPressed: _dirty && !_locked && !_saving ? _save : null, child: const Text('Save changes')),
          ],
        ),
        if (_locked)
          Padding(
            padding: const EdgeInsets.only(top: 6),
            child: Text('The Super Admin role can always do everything.', style: TextStyle(color: c.textSecondary)),
          ),
        const SizedBox(height: 12),
        SegmentedButton<String>(
          segments: const [
            ButtonSegment(value: 'all', label: Text('All branches')),
            ButtonSegment(value: 'branch', label: Text('Own branch')),
            ButtonSegment(value: 'team', label: Text('Own team')),
            ButtonSegment(value: 'self', label: Text('Own records')),
          ],
          selected: {_scope},
          onSelectionChanged: _locked ? null : (s) => setState(() => _scope = s.first),
        ),
        const SizedBox(height: 12),
        Expanded(
          child: ListView(
            children: [
              for (final g in _groups)
                Padding(
                  padding: const EdgeInsets.only(bottom: 12),
                  child: SectionCard(
                    title: g.area,
                    child: Wrap(
                      spacing: 8,
                      runSpacing: 4,
                      children: [
                        for (final p in g.permissions)
                          FilterChip(
                            label: Text(p),
                            selected: _draft.contains(p),
                            onSelected: _locked ? null : (on) => setState(() => on ? _draft.add(p) : _draft.remove(p)),
                          ),
                      ],
                    ),
                  ),
                ),
            ],
          ),
        ),
      ],
    );
    final matrix = Card(
      clipBehavior: Clip.antiAlias,
      child: SingleChildScrollView(
        scrollDirection: Axis.horizontal,
        child: DataTable(
          columnSpacing: 26,
          showCheckboxColumn: false,
          columns: [const DataColumn(label: Text('Roles', style: TextStyle(fontWeight: FontWeight.w700))), for (final g in _groups) DataColumn(label: Text(g.area))],
          rows: [
            for (final r in _roles!)
              DataRow(
                selected: r.id == sel.id,
                onSelectChanged: (_) => setState(() => _pick(r)),
                cells: [
                  DataCell(Text(r.name, style: const TextStyle(color: AppColors.primary, fontWeight: FontWeight.w600))),
                  for (final g in _groups) DataCell(Center(child: _AreaMark(have: g.permissions.where(r.permissions.contains).length, of: g.permissions.length))),
                ],
              ),
          ],
        ),
      ),
    );
    final below = LayoutBuilder(
      builder: (_, box) => box.maxWidth >= 900
          ? Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [SizedBox(width: 260, child: SingleChildScrollView(child: list)), const SizedBox(width: 24), Expanded(child: editor)],
            )
          : ListView(children: [list, const SizedBox(height: 16), SizedBox(height: 700, child: editor)]),
    );
    return ListView(
      children: [
        matrix,
        Padding(
          padding: const EdgeInsets.symmetric(vertical: 8),
          child: Text('Full box: everything in that area. Dash: some of it. Press a role to change it below.', style: TextStyle(color: c.textMuted, fontSize: 12)),
        ),
        SizedBox(height: 720, child: below),
      ],
    );
  }
}

class _AreaMark extends StatelessWidget {
  const _AreaMark({required this.have, required this.of});

  final int have;
  final int of;

  @override
  Widget build(BuildContext context) {
    final icon = have == 0 ? Icons.check_box_outline_blank_rounded : (have == of ? Icons.check_box_rounded : Icons.indeterminate_check_box_rounded);
    return Icon(icon, size: 22, color: have == 0 ? context.colors.textMuted : AppColors.primary, semanticLabel: '$have of $of');
  }
}
