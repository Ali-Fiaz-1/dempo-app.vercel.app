import 'dart:async';

import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/models.dart';
import '../../core/permissions.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import '../auth/auth_controller.dart';
import 'branch_form_dialog.dart';
import 'branches_api.dart';

/// Branch list with employee and department counts (BRCH-01, BRCH-02).
class BranchesScreen extends ConsumerStatefulWidget {
  const BranchesScreen({super.key});

  @override
  ConsumerState<BranchesScreen> createState() => _BranchesScreenState();
}

class _BranchesScreenState extends ConsumerState<BranchesScreen> {
  final _search = TextEditingController();
  Timer? _debounce;
  String? _status;
  List<Branch>? _branches;
  String? _error;
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _debounce?.cancel();
    _search.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final result = await ref.read(branchesApiProvider).list(search: _search.text.trim(), status: _status);
      if (mounted) setState(() => _branches = result);
    } catch (error) {
      if (mounted) setState(() => _error = friendlyError(error));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  void _onSearchChanged(String _) {
    _debounce?.cancel();
    _debounce = Timer(const Duration(milliseconds: 350), _load);
  }

  Future<void> _openForm([Branch? branch]) async {
    final saved = await showDialog<Branch>(context: context, builder: (_) => BranchFormDialog(branch: branch));
    if (saved != null && mounted) {
      showMessage(context, branch == null ? 'Branch "${saved.name}" created.' : 'Branch "${saved.name}" saved.');
      _load();
    }
  }

  Future<void> _toggleActive(Branch branch) async {
    final activate = !branch.isActive;
    if (!activate) {
      final ok = await showDialog<bool>(
        context: context,
        builder: (context) => AlertDialog(
          title: const Text('Deactivate branch?'),
          content: Text('"${branch.name}" will not accept new employees until it is reactivated. Existing records are kept.'),
          actions: [
            TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Cancel')),
            FilledButton(onPressed: () => Navigator.pop(context, true), child: const Text('Deactivate')),
          ],
        ),
      );
      if (ok != true) return;
    }
    try {
      await ref.read(branchesApiProvider).setActive(branch.id, activate);
      if (mounted) showMessage(context, 'Branch ${activate ? 'activated' : 'deactivated'}.');
      _load();
    } catch (error) {
      if (mounted) showMessage(context, friendlyError(error), error: true);
    }
  }

  void _showDetail(Branch branch) {
    showDialog<void>(context: context, builder: (_) => _BranchDetailDialog(branch: branch));
  }

  @override
  Widget build(BuildContext context) {
    final me = ref.watch(currentUserProvider);
    final canManage = me.can(Perm.branchesManage);

    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        PageHeader(
          title: 'Branches',
          subtitle: me.role.scope == 'all' ? 'All branches of the organisation' : 'Your branch',
          actions: [
            if (canManage)
              FilledButton.icon(onPressed: () => _openForm(), icon: const Icon(Icons.add), label: const Text('Add branch')),
          ],
        ),
        const SizedBox(height: 20),
        Wrap(
          spacing: 12,
          runSpacing: 12,
          children: [
            SizedBox(
              width: 320,
              child: TextField(
                controller: _search,
                onChanged: _onSearchChanged,
                decoration: const InputDecoration(hintText: 'Search name, city or code', prefixIcon: Icon(Icons.search)),
              ),
            ),
            SizedBox(
              width: 180,
              child: DropdownButtonFormField<String?>(
                initialValue: _status,
                decoration: const InputDecoration(labelText: 'Status'),
                items: const [
                  DropdownMenuItem(value: null, child: Text('All')),
                  DropdownMenuItem(value: 'active', child: Text('Active')),
                  DropdownMenuItem(value: 'inactive', child: Text('Inactive')),
                ],
                onChanged: (value) {
                  _status = value;
                  _load();
                },
              ),
            ),
          ],
        ),
        const SizedBox(height: 20),
        if (_loading && _branches == null)
          const Padding(padding: EdgeInsets.all(16), child: SkeletonList())
        else if (_error != null)
          ErrorView(message: _error!, onRetry: _load)
        else if (_branches!.isEmpty)
          const EmptyView(message: 'No branches match your search.', icon: Icons.apartment_outlined)
        else
          LayoutBuilder(
            builder: (context, constraints) {
              const gap = 16.0;
              final columns = (constraints.maxWidth / 340).floor().clamp(1, 4);
              final width = (constraints.maxWidth - gap * (columns - 1)) / columns;
              return Wrap(
                spacing: gap,
                runSpacing: gap,
                children: [
                  for (final branch in _branches!)
                    SizedBox(
                      width: width,
                      child: _BranchCard(
                        branch: branch,
                        canManage: canManage,
                        onOpen: () => _showDetail(branch),
                        onEdit: () => _openForm(branch),
                        onToggleActive: () => _toggleActive(branch),
                      ),
                    ),
                ],
              );
            },
          ),
      ],
    );
  }
}

class _BranchCard extends StatelessWidget {
  const _BranchCard({
    required this.branch,
    required this.canManage,
    required this.onOpen,
    required this.onEdit,
    required this.onToggleActive,
  });

  final Branch branch;
  final bool canManage;
  final VoidCallback onOpen;
  final VoidCallback onEdit;
  final VoidCallback onToggleActive;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Card(
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: onOpen,
        child: Padding(
          padding: const EdgeInsets.all(18),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Container(
                    width: 44,
                    height: 44,
                    decoration: BoxDecoration(
                      color: AppColors.primary.withValues(alpha: 0.14),
                      borderRadius: BorderRadius.circular(12),
                    ),
                    alignment: Alignment.center,
                    child: Text(branch.code, style: const TextStyle(color: AppColors.primary, fontWeight: FontWeight.w700, fontSize: 12)),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(branch.name, style: text.titleMedium?.copyWith(fontWeight: FontWeight.w600), maxLines: 1, overflow: TextOverflow.ellipsis),
                        Text(branch.city, style: TextStyle(color: context.colors.textSecondary)),
                      ],
                    ),
                  ),
                  if (canManage)
                    PopupMenuButton<String>(
                      tooltip: 'Actions',
                      onSelected: (value) => value == 'edit' ? onEdit() : onToggleActive(),
                      itemBuilder: (_) => [
                        const PopupMenuItem(value: 'edit', child: Text('Edit')),
                        PopupMenuItem(value: 'toggle', child: Text(branch.isActive ? 'Deactivate' : 'Activate')),
                      ],
                    ),
                ],
              ),
              const SizedBox(height: 14),
              Row(
                children: [
                  Expanded(child: _Metric(label: 'Employees', value: '${branch.employeeCount}')),
                  Expanded(child: _Metric(label: 'Departments', value: '${branch.departmentCount}')),
                  StatusChip(branch.status),
                ],
              ),
              const SizedBox(height: 14),
              const Divider(),
              const SizedBox(height: 10),
              Row(
                children: [
                  AppAvatar(name: branch.managerName ?? '?', size: 28),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      branch.managerName ?? 'No manager assigned',
                      style: TextStyle(color: branch.managerName == null ? context.colors.textMuted : context.colors.textPrimary),
                      overflow: TextOverflow.ellipsis,
                    ),
                  ),
                  Icon(Icons.schedule, size: 16, color: context.colors.textSecondary),
                  const SizedBox(width: 4),
                  Text('${t12(branch.workStart)}–${t12(branch.workEnd)}', style: TextStyle(color: context.colors.textSecondary, fontSize: 12)),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _Metric extends StatelessWidget {
  const _Metric({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(value, style: Theme.of(context).textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w700)),
        Text(label, style: TextStyle(color: context.colors.textSecondary, fontSize: 12)),
      ],
    );
  }
}

class _BranchDetailDialog extends ConsumerWidget {
  const _BranchDetailDialog({required this.branch});

  final Branch branch;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return AlertDialog(
      title: Row(
        children: [
          Expanded(child: Text(branch.name)),
          StatusChip(branch.status),
        ],
      ),
      content: SizedBox(
        width: 480,
        child: SingleChildScrollView(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisSize: MainAxisSize.min,
            children: [
              InfoRow(label: 'Code', value: branch.code, icon: Icons.tag),
              InfoRow(label: 'City', value: branch.city, icon: Icons.location_city),
              InfoRow(label: 'Address', value: branch.address, icon: Icons.place_outlined),
              InfoRow(label: 'Mobile number', value: branch.phone, icon: Icons.phone_outlined),
              InfoRow(label: 'Manager', value: branch.managerName, icon: Icons.person_outline),
              InfoRow(label: 'Working hours', value: '${t12(branch.workStart)} – ${t12(branch.workEnd)}', icon: Icons.schedule),
              InfoRow(label: 'Off days', value: branch.offDaysLabel, icon: Icons.event_busy_outlined),
              const SizedBox(height: 16),
              Text('Departments', style: Theme.of(context).textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w600)),
              const SizedBox(height: 8),
              FutureBuilder<List<Department>>(
                future: ref.read(branchesApiProvider).departments(branchId: branch.id),
                builder: (context, snapshot) {
                  if (snapshot.hasError) return Text(friendlyError(snapshot.error!));
                  if (!snapshot.hasData) return const LinearProgressIndicator();
                  final departments = snapshot.data!;
                  if (departments.isEmpty) return Text('No departments yet.', style: TextStyle(color: context.colors.textMuted));
                  return Column(
                    children: [
                      for (final d in departments)
                        ListTile(
                          dense: true,
                          contentPadding: EdgeInsets.zero,
                          leading: const Icon(Icons.workspaces_outline, size: 20),
                          title: Text(d.name),
                          trailing: Text('${d.employeeCount} employees', style: TextStyle(color: context.colors.textSecondary)),
                        ),
                    ],
                  );
                },
              ),
            ],
          ),
        ),
      ),
      actions: [TextButton(onPressed: () => Navigator.pop(context), child: const Text('Close'))],
    );
  }
}
