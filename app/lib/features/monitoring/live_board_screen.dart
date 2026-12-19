import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/models.dart';
import '../../core/permissions.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import '../auth/auth_controller.dart';
import '../branches/branches_api.dart';
import 'live_api.dart';
import 'live_states.dart';
import 'viewer_dialog.dart';

/// Live status board: who is working, idle, away or absent right now. Refreshes itself.
class LiveBoardScreen extends ConsumerStatefulWidget {
  const LiveBoardScreen({super.key});

  @override
  ConsumerState<LiveBoardScreen> createState() => _LiveBoardScreenState();
}

class _LiveBoardScreenState extends ConsumerState<LiveBoardScreen> {
  LiveStatus? _data;
  List<BranchCount> _counts = const [];
  List<Branch> _branches = const [];
  String? _branchId;
  String? _state;
  String _search = '';
  String? _error;
  Timer? _timer;
  bool _loading = false;

  @override
  void initState() {
    super.initState();
    _load();
    final me = ref.read(currentUserProvider);
    if (me.role.scope == 'all' && me.canAny(Perm.anyBranches)) {
      ref.read(branchesApiProvider).list(status: 'active').then((b) {
        if (mounted) setState(() => _branches = b);
      }).catchError((_) {});
    }
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  Future<void> _load() async {
    if (_loading) return;
    _loading = true;
    _timer?.cancel();
    final api = ref.read(liveApiProvider);
    try {
      final data = await api.status(branchId: _branchId);
      List<BranchCount> counts = _counts;
      try {
        counts = await api.headcount();
      } catch (_) {
        // the headcount needs Entry/Exit zones; leave it out if it fails
      }
      if (mounted) {
        setState(() {
          _data = data;
          _counts = counts;
          _error = null;
        });
      }
    } catch (e) {
      if (mounted) setState(() => _error = friendlyError(e));
    } finally {
      _loading = false;
      if (mounted) _timer = Timer(Duration(seconds: _data?.refreshSeconds ?? 10), _load);
    }
  }

  @override
  Widget build(BuildContext context) {
    final me = ref.watch(currentUserProvider);
    final data = _data;
    final now = DateTime.now();
    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        PageHeader(
          title: 'Live board',
          subtitle: data == null
              ? 'Who is in, working or away right now'
              : 'Updated ${DateFormat.Hms().format(data.generatedAt)} · refreshes every ${data.refreshSeconds} s',
          actions: [
            OutlinedButton.icon(onPressed: _load, icon: const Icon(Icons.refresh_rounded, size: 18), label: const Text('Refresh')),
          ],
        ),
        const SizedBox(height: 20),
        if (_error != null && data == null)
          ErrorView(message: _error!, onRetry: _load)
        else if (data == null)
          const SkeletonList(rows: 8)
        else ...[
          _Totals(totals: data.totals, selected: _state, onSelect: (s) => setState(() => _state = s)),
          if (_counts.any((c) => c.entered + c.exited > 0)) ...[
            const SizedBox(height: 14),
            _Headcount(counts: _counts),
          ],
          const SizedBox(height: 16),
          Wrap(
            spacing: 12,
            runSpacing: 12,
            children: [
              SizedBox(
                width: 280,
                child: TextField(
                  onChanged: (v) => setState(() => _search = v.trim().toLowerCase()),
                  decoration: const InputDecoration(hintText: 'Search name or code', prefixIcon: Icon(Icons.search)),
                ),
              ),
              if (_branches.length > 1)
                SizedBox(
                  width: 220,
                  child: DropdownButtonFormField<String?>(
                    initialValue: _branchId,
                    decoration: const InputDecoration(labelText: 'Branch'),
                    items: [
                      const DropdownMenuItem(value: null, child: Text('All branches')),
                      for (final b in _branches) DropdownMenuItem(value: b.id, child: Text(b.name)),
                    ],
                    onChanged: (v) {
                      setState(() => _branchId = v);
                      _load();
                    },
                  ),
                ),
            ],
          ),
          if (_error != null)
            Padding(
              padding: const EdgeInsets.only(top: 10),
              child: Text('Could not refresh: $_error', style: const TextStyle(color: AppColors.danger)),
            ),
          const SizedBox(height: 16),
          _Rows(
            rows: [
              for (final r in data.rows)
                if ((_state == null || r.state == _state) &&
                    (_search.isEmpty || r.fullName.toLowerCase().contains(_search) || r.code.toLowerCase().contains(_search)))
                  r,
            ],
            now: now,
            me: me,
          ),
        ],
      ],
    );
  }
}

class _Totals extends StatelessWidget {
  const _Totals({required this.totals, required this.selected, required this.onSelect});

  final Map<String, int> totals;
  final String? selected;
  final void Function(String?) onSelect;

  @override
  Widget build(BuildContext context) {
    return Wrap(
      spacing: 8,
      runSpacing: 8,
      children: [
        ChoiceChip(
          label: Text('All ${totals['employees'] ?? 0}'),
          selected: selected == null,
          onSelected: (_) => onSelect(null),
        ),
        for (final s in liveStateOrder)
          if ((totals[s] ?? 0) > 0)
            ChoiceChip(
              avatar: CircleAvatar(backgroundColor: liveState(s).$2, radius: 5),
              label: Text('${liveState(s).$1} ${totals[s]}'),
              selected: selected == s,
              onSelected: (on) => onSelect(on ? s : null),
            ),
      ],
    );
  }
}

class _Headcount extends StatelessWidget {
  const _Headcount({required this.counts});

  final List<BranchCount> counts;

  @override
  Widget build(BuildContext context) {
    return Wrap(
      spacing: 12,
      runSpacing: 12,
      children: [
        for (final b in counts.where((c) => c.entered + c.exited > 0))
          SizedBox(
            width: 260,
            child: StatCard(
              label: 'Inside now · ${b.branchName}',
              value: '${b.inside}',
              icon: Icons.door_front_door_outlined,
              color: AppColors.info,
              caption: 'Door count today: ${b.entered} in, ${b.exited} out',
            ),
          ),
      ],
    );
  }
}

class _Rows extends StatelessWidget {
  const _Rows({required this.rows, required this.now, required this.me});

  final List<LiveRow> rows;
  final DateTime now;
  final Me me;

  @override
  Widget build(BuildContext context) {
    if (rows.isEmpty) return const EmptyView(message: 'Nobody matches this filter.', icon: Icons.sensors_off_outlined);
    final c = context.colors;
    final canWatch = me.can(Perm.monitoringView);
    return Card(
      child: Column(
        children: [
          for (final (i, r) in rows.indexed) ...[
            if (i > 0) Divider(height: 1, color: c.border),
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
              child: Row(
                children: [
                  AppAvatar(name: r.fullName, url: r.photoUrl, size: 36),
                  const SizedBox(width: 12),
                  Expanded(
                    flex: 3,
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(r.fullName, style: const TextStyle(fontWeight: FontWeight.w600), overflow: TextOverflow.ellipsis),
                        Text(
                          [r.code, r.branchName, ?r.department].join(' · '),
                          style: TextStyle(color: c.textSecondary, fontSize: 12),
                          overflow: TextOverflow.ellipsis,
                        ),
                      ],
                    ),
                  ),
                  Expanded(
                    flex: 3,
                    child: Wrap(
                      spacing: 8,
                      runSpacing: 4,
                      crossAxisAlignment: WrapCrossAlignment.center,
                      children: [
                        AppBadge(liveState(r.state).$1, color: liveState(r.state).$2),
                        if (r.posture == 'bad') const AppBadge('Bad posture', color: AppColors.warning, dot: false),
                        Text(sinceText(r.since, now), style: TextStyle(color: c.textMuted, fontSize: 12)),
                      ],
                    ),
                  ),
                  if (MediaQuery.sizeOf(context).width > 900)
                    Expanded(
                      flex: 2,
                      child: Text(
                        [
                          if (r.checkIn != null) 'In ${t12(r.checkIn)}',
                          if (r.checkOut != null) 'Out ${t12(r.checkOut)}',
                          if (r.breakMinutes > 0) 'Breaks ${r.breakMinutes} min',
                          if (r.source == 'camera') 'by camera',
                        ].join(' · '),
                        style: TextStyle(color: c.textSecondary, fontSize: 12),
                      ),
                    ),
                  if (canWatch && r.employeeId != me.employeeId)
                    PopupMenuButton<String>(
                      tooltip: 'View live',
                      icon: const Icon(Icons.visibility_outlined),
                      onSelected: (kind) => showViewerDialog(context, employeeId: r.employeeId, name: r.fullName, kind: kind),
                      itemBuilder: (_) => const [
                        PopupMenuItem(
                          value: 'screen',
                          child: ListTile(dense: true, leading: Icon(Icons.screen_share_outlined), title: Text('View screen')),
                        ),
                        PopupMenuItem(
                          value: 'webcam',
                          child: ListTile(dense: true, leading: Icon(Icons.videocam_outlined), title: Text('View webcam')),
                        ),
                      ],
                    )
                  else
                    const SizedBox(width: 40),
                ],
              ),
            ),
          ],
        ],
      ),
    );
  }
}
