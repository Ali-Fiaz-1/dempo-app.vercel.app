import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/models.dart';
import '../../core/permissions.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import '../auth/auth_controller.dart';
import '../branches/branches_api.dart';
import '../employees/employees_api.dart';
import 'teams_api.dart';

final _teamsProvider = FutureProvider.autoDispose<List<Team>>((ref) => ref.watch(teamsApiProvider).list(includeInactive: true));

/// Teams: HR, branch managers and the Super Admin create teams and choose the lead and members.
/// A Team Lead sees (read only) the teams they lead, and the app limits them to those people.
class TeamsScreen extends ConsumerWidget {
  const TeamsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final me = ref.watch(currentUserProvider);
    final canManage = me.can(Perm.teamsManage);
    final teams = ref.watch(_teamsProvider);
    final c = context.colors;
    return Padding(
      padding: const EdgeInsets.all(24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          PageHeader(
            title: 'Teams',
            subtitle: canManage ? 'Group people into teams with a lead' : 'The teams you lead',
            actions: [
              if (canManage)
                FilledButton.icon(
                  icon: const Icon(Icons.add),
                  label: const Text('New team'),
                  onPressed: () async {
                    final ok = await showDialog<bool>(context: context, builder: (_) => const TeamDialog());
                    if (ok == true) ref.invalidate(_teamsProvider);
                  },
                ),
            ],
          ),
          const SizedBox(height: 16),
          Expanded(
            child: teams.when(
              loading: () => const Center(child: CircularProgressIndicator()),
              error: (e, _) => EmptyState(title: 'Could not load teams', message: '$e', icon: Icons.error_outline, color: AppColors.danger),
              data: (items) => items.isEmpty
                  ? EmptyState(
                      title: canManage ? 'No teams yet' : 'You do not lead a team yet',
                      message: canManage ? 'Create a team, choose its lead and add the people.' : 'Ask HR or your manager to make you the lead of a team.',
                      icon: Icons.diversity_3_outlined,
                    )
                  : ListView.separated(
                      itemCount: items.length,
                      separatorBuilder: (_, _) => const SizedBox(height: 12),
                      itemBuilder: (_, i) {
                        final t = items[i];
                        return Container(
                          padding: const EdgeInsets.all(16),
                          decoration: BoxDecoration(color: c.surface, borderRadius: BorderRadius.circular(AppRadius.lg), border: Border.all(color: c.border)),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Row(
                                children: [
                                  Expanded(child: Text(t.name, style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w700))),
                                  if (!t.isActive)
                                    const Padding(padding: EdgeInsets.only(right: 8), child: Chip(label: Text('Inactive'), visualDensity: VisualDensity.compact)),
                                  if (canManage)
                                    IconButton(
                                      tooltip: 'Edit team',
                                      icon: const Icon(Icons.edit_outlined),
                                      onPressed: () async {
                                        final ok = await showDialog<bool>(context: context, builder: (_) => TeamDialog(team: t));
                                        if (ok == true) ref.invalidate(_teamsProvider);
                                      },
                                    ),
                                ],
                              ),
                              Text(
                                '${t.branchName} · Lead: ${t.leadName ?? 'not chosen'} · ${t.members.length} ${t.members.length == 1 ? 'person' : 'people'}',
                                style: TextStyle(color: c.textSecondary),
                              ),
                              if ((t.description ?? '').isNotEmpty) ...[
                                const SizedBox(height: 4),
                                Text(t.description!, style: TextStyle(color: c.textMuted)),
                              ],
                              if (t.members.isNotEmpty) ...[
                                const SizedBox(height: 10),
                                Wrap(spacing: 8, runSpacing: 6, children: [for (final m in t.members) Chip(label: Text(m.fullName), visualDensity: VisualDensity.compact)]),
                              ],
                            ],
                          ),
                        );
                      },
                    ),
            ),
          ),
        ],
      ),
    );
  }
}

class TeamDialog extends ConsumerStatefulWidget {
  const TeamDialog({super.key, this.team});

  final Team? team;

  @override
  ConsumerState<TeamDialog> createState() => _TeamDialogState();
}

class _TeamDialogState extends ConsumerState<TeamDialog> {
  final _form = GlobalKey<FormState>();
  late final _name = TextEditingController(text: widget.team?.name);
  late final _description = TextEditingController(text: widget.team?.description);
  final _search = TextEditingController();
  late String? _branch = widget.team?.branchId;
  late String? _lead = widget.team?.leadId;
  late final Set<String> _members = {for (final m in widget.team?.members ?? const <TeamMemberRef>[]) m.employeeId};
  late bool _active = widget.team?.isActive ?? true;
  List<LeadChoice> _leads = const [];
  List<Employee> _people = const [];
  final Map<String, String> _known = {};
  bool _saving = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    for (final m in widget.team?.members ?? const <TeamMemberRef>[]) {
      _known[m.employeeId] = m.fullName;
    }
    if (_branch != null) _loadBranch();
  }

  @override
  void dispose() {
    _name.dispose();
    _description.dispose();
    _search.dispose();
    super.dispose();
  }

  Future<void> _loadBranch() async {
    final branch = _branch;
    if (branch == null) return;
    try {
      final leads = await ref.read(teamsApiProvider).leadChoices(branch);
      final people = await ref.read(employeesApiProvider).list(EmployeeQuery(branchId: branch, status: 'active', search: _search.text.trim(), pageSize: 50));
      if (!mounted) return;
      setState(() {
        _leads = leads;
        _people = people.items;
        for (final p in people.items) {
          _known[p.id] = p.fullName;
        }
        if (_lead != null && !leads.any((l) => l.id == _lead)) _lead = null;
      });
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    }
  }

  Future<void> _save() async {
    if (!_form.currentState!.validate()) return;
    setState(() {
      _saving = true;
      _error = null;
    });
    final api = ref.read(teamsApiProvider);
    try {
      final body = {
        'name': _name.text.trim(),
        'description': _description.text.trim().isEmpty ? null : _description.text.trim(),
        'lead_user_id': _lead,
        'member_ids': _members.toList(),
      };
      if (widget.team == null) {
        await api.create({...body, 'branch_id': _branch});
      } else {
        await api.update(widget.team!.id, {...body, 'is_active': _active});
      }
      if (mounted) Navigator.of(context).pop(true);
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final branches = (ref.watch(_branchesProvider).value ?? const <Branch>[]).where((b) => b.status == 'active' || b.id == _branch).toList();
    return AlertDialog(
      title: Text(widget.team == null ? 'New team' : 'Edit team'),
      content: SizedBox(
        width: 520,
        child: Form(
          key: _form,
          child: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                if (_error != null)
                  Container(
                    width: double.infinity,
                    margin: const EdgeInsets.only(bottom: 14),
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(color: AppColors.danger.withValues(alpha: 0.10), borderRadius: BorderRadius.circular(AppRadius.md)),
                    child: Text(_error!, style: const TextStyle(color: AppColors.danger)),
                  ),
                TextFormField(
                  controller: _name,
                  decoration: const InputDecoration(labelText: 'Team name'),
                  validator: (v) => (v ?? '').trim().length < 2 ? 'Enter a name.' : null,
                ),
                const SizedBox(height: 14),
                TextFormField(controller: _description, decoration: const InputDecoration(labelText: 'What does this team do? (optional)')),
                const SizedBox(height: 14),
                DropdownButtonFormField<String>(
                  initialValue: branches.any((b) => b.id == _branch) ? _branch : null,
                  decoration: const InputDecoration(labelText: 'Branch'),
                  items: [for (final b in branches) DropdownMenuItem(value: b.id, child: Text(b.name))],
                  onChanged: widget.team != null
                      ? null
                      : (v) {
                          setState(() {
                            _branch = v;
                            _lead = null;
                            _members.clear();
                          });
                          _loadBranch();
                        },
                  validator: (v) => v == null ? 'Choose a branch.' : null,
                ),
                const SizedBox(height: 14),
                DropdownButtonFormField<String>(
                  initialValue: _leads.any((l) => l.id == _lead) ? _lead : null,
                  decoration: const InputDecoration(labelText: 'Team lead', helperText: 'Only people with the Team Lead or Branch Manager role are listed.'),
                  items: [for (final l in _leads) DropdownMenuItem(value: l.id, child: Text('${l.fullName} (${l.roleName})'))],
                  onChanged: (v) => setState(() => _lead = v),
                ),
                const SizedBox(height: 14),
                Text('People in the team (${_members.length})', style: const TextStyle(fontWeight: FontWeight.w700)),
                const SizedBox(height: 6),
                TextField(
                  controller: _search,
                  decoration: const InputDecoration(labelText: 'Search people', prefixIcon: Icon(Icons.search)),
                  onSubmitted: (_) => _loadBranch(),
                ),
                const SizedBox(height: 8),
                Container(
                  height: 190,
                  decoration: BoxDecoration(border: Border.all(color: c.border), borderRadius: BorderRadius.circular(AppRadius.md)),
                  child: _branch == null
                      ? Center(child: Text('Choose a branch first.', style: TextStyle(color: c.textMuted)))
                      : ListView(
                          children: [
                            for (final p in _people)
                              CheckboxListTile(
                                dense: true,
                                value: _members.contains(p.id),
                                title: Text(p.fullName),
                                subtitle: Text(p.position ?? p.email),
                                onChanged: (v) => setState(() => v == true ? _members.add(p.id) : _members.remove(p.id)),
                              ),
                          ],
                        ),
                ),
                if (widget.team != null) ...[
                  const SizedBox(height: 8),
                  SwitchListTile(
                    contentPadding: EdgeInsets.zero,
                    title: const Text('Team is active'),
                    subtitle: const Text('An inactive team gives its lead no access. Nothing is deleted.'),
                    value: _active,
                    onChanged: (v) => setState(() => _active = v),
                  ),
                ],
              ],
            ),
          ),
        ),
      ),
      actions: [
        TextButton(onPressed: _saving ? null : () => Navigator.of(context).pop(false), child: const Text('Cancel')),
        FilledButton(onPressed: _saving ? null : _save, child: Text(widget.team == null ? 'Create team' : 'Save')),
      ],
    );
  }
}

final _branchesProvider = FutureProvider.autoDispose<List<Branch>>((ref) => ref.watch(branchesApiProvider).list());
