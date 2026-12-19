import 'package:material_ui/material_ui.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import 'profiles_api.dart';

/// Settings → AI profiles (POST-04): the Super Admin edits the posture and movement limits and assigns each profile
/// to departments and positions. For an employee the position's profile wins, then the department's, then the default.
class ProfilesTab extends ConsumerStatefulWidget {
  const ProfilesTab({super.key});

  @override
  ConsumerState<ProfilesTab> createState() => _ProfilesTabState();
}

class _ProfilesTabState extends ConsumerState<ProfilesTab> {
  List<ThresholdProfile>? _profiles;
  ProfileOptions? _options;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final api = ref.read(profilesApiProvider);
      final results = await Future.wait([api.list(), api.options()]);
      if (!mounted) return;
      setState(() {
        _profiles = results[0] as List<ThresholdProfile>;
        _options = results[1] as ProfileOptions;
        _error = null;
      });
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    }
  }

  Future<void> _run(Future<void> Function() action, String done) async {
    try {
      await action();
      if (mounted) AppToast.show(context, done, kind: ToastKind.success);
      await _load();
    } on ApiException catch (e) {
      if (mounted) AppToast.show(context, e.message, kind: ToastKind.error);
    }
  }

  Future<void> _edit([ThresholdProfile? profile]) async {
    final body = await showDialog<Map<String, dynamic>>(
      context: context,
      builder: (_) => ProfileDialog(profile: profile, options: _options!, taken: _takenPositions(profile)),
    );
    if (body == null) return;
    final api = ref.read(profilesApiProvider);
    await _run(() => profile == null ? api.create(body) : api.update(profile.id, body), profile == null ? 'Profile added.' : 'Profile saved.');
  }

  Map<String, String> _takenPositions(ThresholdProfile? own) => {
        for (final p in _profiles ?? <ThresholdProfile>[])
          if (p.id != own?.id)
            for (final position in p.positions) position.toLowerCase(): p.name,
      };

  Future<void> _delete(ThresholdProfile p) async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text('Delete "${p.name}"?'),
        content: const Text('Its departments and positions go back to the default profile.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.pop(context, true), child: const Text('Delete')),
        ],
      ),
    );
    if (ok == true) await _run(() => ref.read(profilesApiProvider).delete(p.id), 'Profile deleted.');
  }

  @override
  Widget build(BuildContext context) {
    if (_error != null) return ErrorView(message: _error!, onRetry: _load);
    final profiles = _profiles;
    if (profiles == null) return const SkeletonList();
    final departments = {for (final d in _options!.departments) d.id: d.label};
    return ListView(
      children: [
        SectionCard(
          title: 'Camera rules',
          subtitle: 'The limits the cameras use to judge posture and activity. The position\'s profile is used first, '
              'then the department\'s, then the default. Cameras pick up a change within 5 minutes.',
          trailing: FilledButton.icon(onPressed: () => _edit(), icon: const Icon(Icons.add), label: const Text('Add profile')),
          child: Column(
            children: [
              for (final p in profiles)
                Padding(
                  padding: const EdgeInsets.only(bottom: 10),
                  child: _ProfileCard(
                    profile: p,
                    departments: [for (final id in p.departmentIds) departments[id] ?? 'Unknown'],
                    onEdit: () => _edit(p),
                    onDefault: p.isDefault
                        ? null
                        : () => _run(() => ref.read(profilesApiProvider).update(p.id, {'is_default': true}), '"${p.name}" is now the default.'),
                    onDelete: p.isDefault ? null : () => _delete(p),
                  ),
                ),
            ],
          ),
        ),
      ],
    );
  }
}

class _ProfileCard extends StatelessWidget {
  const _ProfileCard({required this.profile, required this.departments, required this.onEdit, this.onDefault, this.onDelete});

  final ThresholdProfile profile;
  final List<String> departments;
  final VoidCallback onEdit;
  final VoidCallback? onDefault;
  final VoidCallback? onDelete;

  @override
  Widget build(BuildContext context) {
    final p = profile;
    String n(double v) => v == v.roundToDouble() ? v.toStringAsFixed(0) : v.toString();
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(border: Border.all(color: context.colors.border), borderRadius: BorderRadius.circular(10)),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Text(p.name, style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 15)),
              const SizedBox(width: 8),
              if (p.isDefault) const AppBadge('Default', color: AppColors.accent),
              const Spacer(),
              Text('${p.employeeCount} ${p.employeeCount == 1 ? 'person' : 'people'}', style: TextStyle(color: context.colors.textMuted)),
              const SizedBox(width: 8),
              PopupMenuButton<String>(
                tooltip: 'More',
                onSelected: (v) => switch (v) {
                  'edit' => onEdit(),
                  'default' => onDefault?.call(),
                  _ => onDelete?.call(),
                },
                itemBuilder: (_) => [
                  const PopupMenuItem(value: 'edit', child: Text('Edit')),
                  if (onDefault != null) const PopupMenuItem(value: 'default', child: Text('Make default')),
                  if (onDelete != null) const PopupMenuItem(value: 'delete', child: Text('Delete')),
                ],
              ),
            ],
          ),
          if (p.description != null && p.description!.isNotEmpty)
            Text(p.description!, style: TextStyle(color: context.colors.textSecondary, fontSize: 13)),
          const SizedBox(height: 8),
          Wrap(
            spacing: 6,
            runSpacing: 6,
            children: [
              _Value('Neck', '${n(p.neck)}°'),
              _Value('Body lean', '${n(p.torso)}°'),
              _Value('Shoulder tilt', '${n(p.tilt)}°'),
              _Value('Movement limit', n(p.movement)),
              _Value('Short break after', '${p.idleAfter} min'),
              _Value('No activity after', '${p.inactiveAfter} min'),
            ],
          ),
          const SizedBox(height: 8),
          Text(
            [
              if (departments.isNotEmpty) 'Departments: ${departments.join(', ')}',
              if (p.positions.isNotEmpty) 'Positions: ${p.positions.join(', ')}',
              if (departments.isEmpty && p.positions.isEmpty) p.isDefault ? 'Used by everyone not assigned elsewhere' : 'Not assigned yet',
            ].join('   ·   '),
            style: TextStyle(color: context.colors.textMuted, fontSize: 12),
          ),
        ],
      ),
    );
  }
}

class _Value extends StatelessWidget {
  const _Value(this.label, this.value);

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
        decoration: BoxDecoration(color: context.colors.surfaceHigh, borderRadius: BorderRadius.circular(6)),
        child: Text('$label  $value', style: const TextStyle(fontSize: 12, fontFeatures: tabularFigures)),
      );
}

/// Add or edit a profile. Pops the request body, or null.
class ProfileDialog extends StatefulWidget {
  const ProfileDialog({super.key, this.profile, required this.options, this.taken = const {}});

  final ThresholdProfile? profile;
  final ProfileOptions options;
  final Map<String, String> taken; // lower-case position -> the profile that has it

  @override
  State<ProfileDialog> createState() => _ProfileDialogState();
}

class _ProfileDialogState extends State<ProfileDialog> {
  final _form = GlobalKey<FormState>();
  late final _name = TextEditingController(text: widget.profile?.name ?? '');
  late final _description = TextEditingController(text: widget.profile?.description ?? '');
  late final _neck = TextEditingController(text: _num(widget.profile?.neck ?? 30));
  late final _torso = TextEditingController(text: _num(widget.profile?.torso ?? 20));
  late final _tilt = TextEditingController(text: _num(widget.profile?.tilt ?? 10));
  late final _movement = TextEditingController(text: _num(widget.profile?.movement ?? 0.03));
  late final _idle = TextEditingController(text: '${widget.profile?.idleAfter ?? 3}');
  late final _inactive = TextEditingController(text: '${widget.profile?.inactiveAfter ?? 15}');
  late final Set<String> _departments = {...?widget.profile?.departmentIds};
  late final Set<String> _positions = {...?widget.profile?.positions};

  static String _num(double v) => v == v.roundToDouble() ? v.toStringAsFixed(0) : v.toString();

  @override
  void dispose() {
    for (final c in [_name, _description, _neck, _torso, _tilt, _movement, _idle, _inactive]) {
      c.dispose();
    }
    super.dispose();
  }

  String? Function(String?) _range(double min, double max, {bool whole = false}) => (v) {
        final n = double.tryParse((v ?? '').trim());
        if (n == null || (whole && n != n.roundToDouble())) return whole ? 'A whole number' : 'A number';
        if (n < min || n > max) return '$min to $max';
        return null;
      };

  Widget _field(TextEditingController c, String label, String help, String? Function(String?) check) => SizedBox(
        width: 190,
        child: TextFormField(
          controller: c,
          decoration: InputDecoration(labelText: label, helperText: help),
          keyboardType: const TextInputType.numberWithOptions(decimal: true),
          inputFormatters: [FilteringTextInputFormatter.allow(RegExp(r'[0-9.]'))],
          validator: check,
        ),
      );

  void _save() {
    if (!_form.currentState!.validate()) return;
    final idle = int.parse(_idle.text.trim()), inactive = int.parse(_inactive.text.trim());
    if (inactive <= idle) {
      AppToast.show(context, 'No activity must come after Short break (more minutes).', kind: ToastKind.error);
      return;
    }
    Navigator.pop(context, {
      'name': _name.text.trim(),
      'description': _description.text.trim().isEmpty ? null : _description.text.trim(),
      'max_neck_deg': double.parse(_neck.text.trim()),
      'max_torso_lean_deg': double.parse(_torso.text.trim()),
      'max_shoulder_tilt_deg': double.parse(_tilt.text.trim()),
      'movement_limit': double.parse(_movement.text.trim()),
      'idle_after_minutes': idle,
      'inactive_after_minutes': inactive,
      'department_ids': _departments.toList(),
      'positions': _positions.toList(),
    });
  }

  @override
  Widget build(BuildContext context) {
    final positions = {...widget.options.positions, ..._positions}.toList()..sort((a, b) => a.toLowerCase().compareTo(b.toLowerCase()));
    return AlertDialog(
      title: Text(widget.profile == null ? 'Add profile' : 'Edit ${widget.profile!.name}'),
      content: SizedBox(
        width: 620,
        child: Form(
          key: _form,
          child: SingleChildScrollView(
            padding: const EdgeInsets.only(top: 8),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                TextFormField(
                  controller: _name,
                  decoration: const InputDecoration(labelText: 'Name'),
                  validator: (v) => (v ?? '').trim().length < 2 ? 'At least 2 letters' : null,
                ),
                const SizedBox(height: 12),
                TextFormField(controller: _description, decoration: const InputDecoration(labelText: 'Description (optional)')),
                const SizedBox(height: 20),
                Text('Posture: a frame is bad when one of these is over its limit', style: context.text.titleSmall),
                const SizedBox(height: 14),
                Wrap(spacing: 12, runSpacing: 12, children: [
                  _field(_neck, 'Neck forward (°)', 'Annex B: 30', _range(5, 80)),
                  _field(_torso, 'Body lean (°)', 'Annex B: 20', _range(5, 80)),
                  _field(_tilt, 'Shoulder tilt (°)', 'Annex B: 10', _range(2, 45)),
                ]),
                const SizedBox(height: 16),
                Text('Activity', style: context.text.titleSmall),
                const SizedBox(height: 14),
                Wrap(spacing: 12, runSpacing: 12, children: [
                  _field(_movement, 'Movement limit', 'Annex B: 0.03', _range(0.001, 0.5)),
                  _field(_idle, 'Short break after (min)', 'Still minutes in a row', _range(1, 60, whole: true)),
                  _field(_inactive, 'No activity after (min)', 'Still minutes in a row', _range(2, 240, whole: true)),
                ]),
                const SizedBox(height: 16),
                Text('Departments', style: context.text.titleSmall),
                const SizedBox(height: 6),
                Wrap(spacing: 6, runSpacing: 6, children: [
                  for (final d in widget.options.departments)
                    FilterChip(
                      label: Text(d.label),
                      selected: _departments.contains(d.id),
                      onSelected: (on) => setState(() => on ? _departments.add(d.id) : _departments.remove(d.id)),
                    ),
                ]),
                const SizedBox(height: 16),
                Text('Positions (a position\'s profile wins over its department\'s)', style: context.text.titleSmall),
                const SizedBox(height: 6),
                Wrap(spacing: 6, runSpacing: 6, children: [
                  for (final name in positions)
                    Tooltip(
                      message: widget.taken[name.toLowerCase()] == null ? '' : 'Already in ${widget.taken[name.toLowerCase()]}',
                      child: FilterChip(
                        label: Text(name),
                        selected: _positions.contains(name),
                        onSelected: widget.taken[name.toLowerCase()] != null
                            ? null
                            : (on) => setState(() => on ? _positions.add(name) : _positions.remove(name)),
                      ),
                    ),
                ]),
              ],
            ),
          ),
        ),
      ),
      actions: [
        TextButton(onPressed: () => Navigator.pop(context), child: const Text('Cancel')),
        FilledButton(onPressed: _save, child: const Text('Save')),
      ],
    );
  }
}
