import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/models.dart';
import '../../core/permissions.dart';
import '../../core/theme.dart';
import '../../shared/open_link.dart';
import '../../shared/widgets.dart';
import '../auth/auth_controller.dart';
import '../branches/branches_api.dart';
import '../teams/teams_api.dart';
import 'meetings_api.dart';

final _upcomingProvider = FutureProvider.autoDispose<List<Meeting>>((ref) => ref.watch(meetingsApiProvider).list('upcoming'));
final _pastProvider = FutureProvider.autoDispose<List<Meeting>>((ref) => ref.watch(meetingsApiProvider).list('past'));

/// Meetings: pasted Google Meet / Zoom link, invitations to a department, a team, a group or one person, accept or decline.
class MeetingsScreen extends ConsumerWidget {
  const MeetingsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final canCreate = ref.watch(currentUserProvider).can(Perm.meetingsCreate);
    return DefaultTabController(
      length: 2,
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            PageHeader(
              title: 'Meetings',
              subtitle: 'Your invitations and the meetings you call',
              actions: [
                if (canCreate)
                  FilledButton.icon(
                    icon: const Icon(Icons.add),
                    label: const Text('New meeting'),
                    onPressed: () async {
                      final ok = await showDialog<bool>(context: context, builder: (_) => const MeetingDialog());
                      if (ok == true) {
                        ref.invalidate(_upcomingProvider);
                        ref.invalidate(_pastProvider);
                      }
                    },
                  ),
              ],
            ),
            const SizedBox(height: 12),
            const TabBar(isScrollable: true, tabAlignment: TabAlignment.start, tabs: [Tab(text: 'Upcoming'), Tab(text: 'Past')]),
            const SizedBox(height: 12),
            const Expanded(child: TabBarView(children: [_MeetingList(upcoming: true), _MeetingList(upcoming: false)])),
          ],
        ),
      ),
    );
  }
}

class _MeetingList extends ConsumerWidget {
  const _MeetingList({required this.upcoming});

  final bool upcoming;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final provider = upcoming ? _upcomingProvider : _pastProvider;
    final data = ref.watch(provider);
    return data.when(
      loading: () => const Center(child: CircularProgressIndicator()),
      error: (e, _) => EmptyState(title: 'Could not load meetings', message: '$e', icon: Icons.error_outline, color: AppColors.danger),
      data: (items) => items.isEmpty
          ? EmptyState(
              title: upcoming ? 'No upcoming meetings' : 'No past meetings',
              message: upcoming ? 'When someone invites you, it appears here.' : null,
              icon: Icons.event_outlined,
            )
          : ListView.separated(
              itemCount: items.length,
              separatorBuilder: (_, _) => const SizedBox(height: 12),
              itemBuilder: (_, i) => _MeetingCard(meeting: items[i], onChanged: () => ref.invalidate(provider), past: !upcoming),
            ),
    );
  }
}

class _MeetingCard extends ConsumerWidget {
  const _MeetingCard({required this.meeting, required this.onChanged, required this.past});

  final Meeting meeting;
  final VoidCallback onChanged;
  final bool past;

  Future<void> _answer(BuildContext context, WidgetRef ref, String response) async {
    try {
      await ref.read(meetingsApiProvider).respond(meeting.id, response);
      onChanged();
    } on ApiException catch (e) {
      if (context.mounted) AppToast.show(context, e.message, kind: ToastKind.error);
    }
  }

  Future<void> _cancel(BuildContext context, WidgetRef ref) async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Cancel this meeting?'),
        content: const Text('Everyone invited is told that it was cancelled.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Keep it')),
          FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Cancel meeting')),
        ],
      ),
    );
    if (ok != true) return;
    try {
      await ref.read(meetingsApiProvider).update(meeting.id, {'cancelled': true});
      onChanged();
    } on ApiException catch (e) {
      if (context.mounted) AppToast.show(context, e.message, kind: ToastKind.error);
    }
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final c = context.colors;
    final m = meeting;
    final when = '${DateFormat('EEE, d MMM yyyy').format(m.startsAt)} · ${DateFormat('h:mm a').format(m.startsAt)} – ${DateFormat('h:mm a').format(m.endsAt)}';
    final counts = 'Accepted ${m.counts['accepted'] ?? 0} · Declined ${m.counts['declined'] ?? 0} · Waiting ${m.counts['pending'] ?? 0}';
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(color: c.surface, borderRadius: BorderRadius.circular(AppRadius.lg), border: Border.all(color: c.border)),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(m.title, style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700, decoration: m.cancelled ? TextDecoration.lineThrough : null)),
              ),
              if (m.cancelled) const AppBadge('Cancelled', color: AppColors.danger) else AppBadge(m.kindText, color: AppColors.info),
            ],
          ),
          const SizedBox(height: 4),
          Text(when, style: TextStyle(color: c.textSecondary, fontWeight: FontWeight.w600)),
          Text('Organizer: ${m.organizerName} · ${m.invitees.length} invited', style: TextStyle(color: c.textMuted)),
          if ((m.agenda ?? '').isNotEmpty) ...[const SizedBox(height: 8), Text(m.agenda!)],
          if (m.canEdit) ...[const SizedBox(height: 6), Text(counts, style: TextStyle(color: c.textMuted, fontSize: 12))],
          const SizedBox(height: 12),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              if (!m.cancelled && !past && (m.link ?? '').isNotEmpty)
                FilledButton.icon(icon: const Icon(Icons.videocam_outlined, size: 18), label: const Text('Join'), onPressed: () => openLink(m.link!)),
              if (!m.cancelled && !past && m.myResponse != null) ...[
                if (m.myResponse != 'accepted') OutlinedButton(onPressed: () => _answer(context, ref, 'accepted'), child: const Text('Accept')),
                if (m.myResponse != 'declined') OutlinedButton(onPressed: () => _answer(context, ref, 'declined'), child: const Text('Decline')),
                AppBadge(
                  m.myResponse == 'accepted' ? 'You accepted' : (m.myResponse == 'declined' ? 'You declined' : 'Waiting for your answer'),
                  color: m.myResponse == 'accepted' ? AppColors.accent : (m.myResponse == 'declined' ? AppColors.danger : AppColors.warning),
                ),
              ],
              if (m.canEdit && !m.cancelled && !past) TextButton(onPressed: () => _cancel(context, ref), child: const Text('Cancel meeting')),
            ],
          ),
        ],
      ),
    );
  }
}

class MeetingDialog extends ConsumerStatefulWidget {
  const MeetingDialog({super.key});

  @override
  ConsumerState<MeetingDialog> createState() => _MeetingDialogState();
}

class _MeetingDialogState extends ConsumerState<MeetingDialog> {
  final _form = GlobalKey<FormState>();
  final _title = TextEditingController();
  final _link = TextEditingController();
  final _agenda = TextEditingController();
  final _search = TextEditingController();
  String _kind = 'group';
  DateTime _day = DateTime.now().add(const Duration(days: 1));
  TimeOfDay _time = const TimeOfDay(hour: 11, minute: 0);
  int _duration = 30;
  String? _department;
  String? _team;
  final Set<String> _users = {};
  List<PersonChoice> _people = const [];
  List<Department> _departments = const [];
  List<Team> _teams = const [];
  bool _saving = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    for (final c in [_title, _link, _agenda, _search]) {
      c.dispose();
    }
    super.dispose();
  }

  Future<void> _load() async {
    try {
      final me = ref.read(currentUserProvider);
      final people = await ref.read(meetingsApiProvider).people(q: _search.text.trim());
      final teams = await ref.read(teamsApiProvider).list();
      final departments = me.role.scope == 'team' ? <Department>[] : await ref.read(branchesApiProvider).departments();
      if (!mounted) return;
      setState(() {
        _people = people;
        _teams = teams;
        _departments = departments;
      });
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    }
  }

  Future<void> _save() async {
    if (!_form.currentState!.validate()) return;
    if (_kind == 'department' && _department == null) return setState(() => _error = 'Choose the department.');
    if (_kind == 'team' && _team == null) return setState(() => _error = 'Choose the team.');
    setState(() {
      _saving = true;
      _error = null;
    });
    final start = DateTime(_day.year, _day.month, _day.day, _time.hour, _time.minute);
    try {
      await ref.read(meetingsApiProvider).create({
        'title': _title.text.trim(),
        'agenda': _agenda.text.trim().isEmpty ? null : _agenda.text.trim(),
        'kind': _kind,
        'starts_at': DateFormat("yyyy-MM-dd'T'HH:mm:00").format(start),
        'duration_minutes': _duration,
        'link': _link.text.trim().isEmpty ? null : _link.text.trim(),
        'department_id': _kind == 'department' ? _department : null,
        'team_id': _kind == 'team' ? _team : null,
        'user_ids': _kind == 'group' || _kind == 'one_to_one' ? _users.toList() : <String>[],
      });
      if (mounted) {
        Navigator.of(context).pop(true);
        AppToast.show(context, 'Meeting created. Everyone invited was told.', kind: ToastKind.success);
      }
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return AlertDialog(
      title: const Text('New meeting'),
      content: SizedBox(
        width: 540,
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
                TextFormField(controller: _title, decoration: const InputDecoration(labelText: 'Title'), validator: (v) => (v ?? '').trim().length < 2 ? 'Enter a title.' : null),
                const SizedBox(height: 14),
                const Text('Who is invited?', style: TextStyle(fontWeight: FontWeight.w700)),
                const SizedBox(height: 6),
                Wrap(spacing: 8, runSpacing: 8, children: [
                  for (final k in const [('group', 'Group'), ('one_to_one', 'One person'), ('team', 'A team'), ('department', 'A department')])
                    if (!(k.$1 == 'department' && _departments.isEmpty))
                      ChoiceChip(label: Text(k.$2), selected: _kind == k.$1, onSelected: (_) => setState(() => _kind = k.$1)),
                ]),
                const SizedBox(height: 10),
                if (_kind == 'department')
                  DropdownButtonFormField<String>(
                    initialValue: _department,
                    decoration: const InputDecoration(labelText: 'Department'),
                    items: [for (final d in _departments) DropdownMenuItem(value: d.id, child: Text(d.name))],
                    onChanged: (v) => setState(() => _department = v),
                  )
                else if (_kind == 'team')
                  DropdownButtonFormField<String>(
                    initialValue: _team,
                    decoration: const InputDecoration(labelText: 'Team', helperText: 'Its members and its lead are invited.'),
                    items: [for (final t in _teams) DropdownMenuItem(value: t.id, child: Text('${t.name} (${t.members.length})'))],
                    onChanged: (v) => setState(() => _team = v),
                  )
                else ...[
                  TextField(controller: _search, decoration: InputDecoration(labelText: 'Search people (${_users.length} chosen)', prefixIcon: const Icon(Icons.search)), onSubmitted: (_) => _load()),
                  const SizedBox(height: 8),
                  Container(
                    height: 170,
                    decoration: BoxDecoration(border: Border.all(color: c.border), borderRadius: BorderRadius.circular(AppRadius.md)),
                    child: ListView(children: [
                      for (final p in _people)
                        CheckboxListTile(
                          dense: true,
                          value: _users.contains(p.id),
                          title: Text(p.name),
                          subtitle: Text([p.role, if (p.branch != null) p.branch!].join(' · ')),
                          onChanged: (v) => setState(() {
                            if (v == true) {
                              if (_kind == 'one_to_one') _users.clear();
                              _users.add(p.id);
                            } else {
                              _users.remove(p.id);
                            }
                          }),
                        ),
                    ]),
                  ),
                ],
                const SizedBox(height: 14),
                Row(children: [
                  Expanded(
                    child: OutlinedButton.icon(
                      icon: const Icon(Icons.calendar_today_outlined, size: 18),
                      label: Text(DateFormat('EEE, d MMM yyyy').format(_day)),
                      onPressed: () async {
                        final d = await showDatePicker(context: context, initialDate: _day, firstDate: DateTime.now(), lastDate: DateTime.now().add(const Duration(days: 365)));
                        if (d != null) setState(() => _day = d);
                      },
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: OutlinedButton.icon(
                      icon: const Icon(Icons.schedule, size: 18),
                      label: Text(_time.format(context)),
                      onPressed: () async {
                        final t = await showTimePicker(context: context, initialTime: _time);
                        if (t != null) setState(() => _time = t);
                      },
                    ),
                  ),
                ]),
                const SizedBox(height: 14),
                DropdownButtonFormField<int>(
                  initialValue: _duration,
                  decoration: const InputDecoration(labelText: 'Length'),
                  items: [for (final m in const [15, 30, 45, 60, 90, 120]) DropdownMenuItem(value: m, child: Text('$m minutes'))],
                  onChanged: (v) => setState(() => _duration = v ?? 30),
                ),
                const SizedBox(height: 14),
                TextFormField(
                  controller: _link,
                  decoration: const InputDecoration(labelText: 'Meeting link (Google Meet, Zoom ...)', helperText: 'Paste the link. People press Join.'),
                  validator: (v) => (v ?? '').trim().isEmpty || (v!.trim().startsWith('http://') || v.trim().startsWith('https://')) ? null : 'The link must start with https://',
                ),
                const SizedBox(height: 14),
                TextField(controller: _agenda, maxLines: 3, decoration: const InputDecoration(labelText: 'Agenda (optional)')),
              ],
            ),
          ),
        ),
      ),
      actions: [
        TextButton(onPressed: _saving ? null : () => Navigator.of(context).pop(false), child: const Text('Cancel')),
        FilledButton(onPressed: _saving ? null : _save, child: const Text('Create & invite')),
      ],
    );
  }
}
