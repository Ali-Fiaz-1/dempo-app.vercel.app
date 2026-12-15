import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';

import '../../core/api_client.dart';
import '../../core/models.dart';
import '../../core/permissions.dart';
import '../../core/providers.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import '../auth/auth_controller.dart';
import '../branches/branches_api.dart';
import '../users/users_api.dart';

class Announcement {
  Announcement.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        title = j['title'] as String,
        body = j['body'] as String,
        audience = j['audience'] as String,
        branch = (j['branch'] as Map?)?['name'] as String?,
        role = (j['role'] as Map?)?['name'] as String?,
        expiresAt = DateTime.tryParse(j['expires_at'] as String? ?? '')?.toLocal(),
        status = j['status'] as String,
        author = (j['created_by'] as Map?)?['full_name'] as String?,
        createdAt = DateTime.tryParse(j['created_at'] as String? ?? '')?.toLocal();

  final String id;
  final String title;
  final String body;
  final String audience;
  final String? branch;
  final String? role;
  final DateTime? expiresAt;
  final String status;
  final String? author;
  final DateTime? createdAt;

  String get audienceText => switch (audience) {
        'branch' => branch ?? 'One branch',
        'role' => '${role ?? 'One role'}${branch == null ? '' : ' · $branch'}',
        _ => 'Everyone',
      };
}

/// Announcements (ANNC-01): everyone reads them; HR and the Super Admin publish, edit and withdraw.
class AnnouncementsScreen extends ConsumerStatefulWidget {
  const AnnouncementsScreen({super.key});

  @override
  ConsumerState<AnnouncementsScreen> createState() => _AnnouncementsScreenState();
}

class _AnnouncementsScreenState extends ConsumerState<AnnouncementsScreen> {
  List<Announcement>? _items;
  String? _error;
  bool _manage = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final api = ref.read(apiClientProvider);
      final data = _manage ? (await api.get('/announcements/manage', query: {'page_size': 50}) as Map<String, dynamic>)['items'] as List : await api.get('/announcements', query: {'limit': 50}) as List;
      if (!mounted) return;
      setState(() {
        _items = data.map((e) => Announcement.fromJson(e as Map<String, dynamic>)).toList();
        _error = null;
      });
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    }
  }

  Future<void> _new() async {
    final saved = await showDialog<bool>(context: context, builder: (_) => const _AnnouncementForm());
    if (saved == true) _load();
  }

  Future<void> _withdraw(Announcement a) async {
    try {
      await ref.read(apiClientProvider).post('/announcements/${a.id}/withdraw');
      if (mounted) AppToast.show(context, 'Announcement withdrawn.', kind: ToastKind.success);
      _load();
    } on ApiException catch (e) {
      if (mounted) AppToast.show(context, e.message, kind: ToastKind.error);
    }
  }

  @override
  Widget build(BuildContext context) {
    final canManage = ref.watch(currentUserProvider).can(Perm.announcementsManage);
    final c = context.colors;
    final items = _items;
    return Padding(
      padding: const EdgeInsets.all(24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          PageHeader(
            title: 'Announcements',
            subtitle: 'News from your company and branch',
            actions: [
              if (canManage) ...[
                FilterChip(
                  label: const Text('Manage'),
                  selected: _manage,
                  onSelected: (v) {
                    setState(() {
                      _manage = v;
                      _items = null;
                    });
                    _load();
                  },
                ),
                FilledButton.icon(onPressed: _new, icon: const Icon(Icons.add, size: 18), label: const Text('New announcement')),
              ],
            ],
          ),
          const SizedBox(height: 16),
          Expanded(
            child: _error != null
                ? ErrorView(message: _error!, onRetry: _load)
                : items == null
                    ? const SkeletonList()
                    : items.isEmpty
                        ? const EmptyState(icon: Icons.campaign_outlined, title: 'No announcements', message: 'Company news will show up here.')
                        : ListView.separated(
                            itemCount: items.length,
                            separatorBuilder: (_, _) => const SizedBox(height: 10),
                            itemBuilder: (_, i) {
                              final a = items[i];
                              return HoverCard(
                                child: Padding(
                                  padding: const EdgeInsets.all(18),
                                  child: Column(
                                    crossAxisAlignment: CrossAxisAlignment.start,
                                    children: [
                                      Row(
                                        children: [
                                          const Icon(Icons.campaign_rounded, color: AppColors.primary, size: 20),
                                          const SizedBox(width: 10),
                                          Expanded(child: Text(a.title, style: context.text.titleMedium?.copyWith(fontWeight: FontWeight.w700))),
                                          if (a.status != 'active') AppBadge(a.status[0].toUpperCase() + a.status.substring(1), color: c.textMuted, dot: false),
                                          if (_manage && a.status == 'active') TextButton(onPressed: () => _withdraw(a), child: const Text('Withdraw')),
                                        ],
                                      ),
                                      const SizedBox(height: 8),
                                      Text(a.body, style: const TextStyle(height: 1.5)),
                                      const SizedBox(height: 10),
                                      Text(
                                        '${a.author ?? 'HR'}  ·  ${a.createdAt == null ? '' : DateFormat('d MMM yyyy').format(a.createdAt!)}  ·  ${a.audienceText}${a.expiresAt == null ? '' : '  ·  until ${DateFormat('d MMM').format(a.expiresAt!)}'}',
                                        style: TextStyle(color: c.textMuted, fontSize: 12),
                                      ),
                                    ],
                                  ),
                                ),
                              );
                            },
                          ),
          ),
        ],
      ),
    );
  }
}

class _AnnouncementForm extends ConsumerStatefulWidget {
  const _AnnouncementForm();

  @override
  ConsumerState<_AnnouncementForm> createState() => _AnnouncementFormState();
}

class _AnnouncementFormState extends ConsumerState<_AnnouncementForm> {
  final _title = TextEditingController();
  final _body = TextEditingController();
  String _audience = 'all';
  String? _branch;
  String? _role;
  DateTime? _expires;
  List<Branch> _branches = const [];
  List<RoleDetail> _roles = const [];
  bool _saving = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    ref.read(branchesApiProvider).list().then((b) {
      if (mounted) setState(() => _branches = b);
    });
    ref.read(usersApiProvider).roles().then((r) {
      if (mounted) setState(() => _roles = r);
    }).catchError((_) {});
  }

  @override
  void dispose() {
    _title.dispose();
    _body.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    if (_title.text.trim().length < 2 || _body.text.trim().isEmpty) {
      setState(() => _error = 'Enter a title and a message.');
      return;
    }
    if ((_audience == 'branch' && _branch == null) || (_audience == 'role' && _role == null)) {
      setState(() => _error = 'Choose who should get it.');
      return;
    }
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await ref.read(apiClientProvider).post('/announcements', data: {
        'title': _title.text.trim(),
        'body': _body.text.trim(),
        'audience': _audience,
        'branch_id': _audience == 'all' ? null : _branch,
        'role_id': _audience == 'role' ? _role : null,
        'expires_at': _expires == null ? null : DateTime(_expires!.year, _expires!.month, _expires!.day, 23, 59).toIso8601String(),
      });
      if (mounted) {
        Navigator.of(context).pop(true);
        AppToast.show(context, 'Announcement published.', kind: ToastKind.success);
      }
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('New announcement'),
      content: SizedBox(
        width: 480,
        child: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              if (_error != null) Padding(padding: const EdgeInsets.only(bottom: 12), child: Text(_error!, style: const TextStyle(color: AppColors.danger))),
              TextField(controller: _title, autofocus: true, decoration: const InputDecoration(labelText: 'Title')),
              const SizedBox(height: 14),
              TextField(controller: _body, maxLines: 4, decoration: const InputDecoration(labelText: 'Message')),
              const SizedBox(height: 14),
              SegmentedButton<String>(
                segments: [
                  const ButtonSegment(value: 'all', label: Text('Everyone')),
                  const ButtonSegment(value: 'branch', label: Text('A branch')),
                  if (_roles.isNotEmpty) const ButtonSegment(value: 'role', label: Text('A role')),
                ],
                selected: {_audience},
                onSelectionChanged: (s) => setState(() => _audience = s.first),
              ),
              if (_audience != 'all') ...[
                const SizedBox(height: 14),
                DropdownButtonFormField<String>(
                  initialValue: _branch,
                  decoration: InputDecoration(labelText: _audience == 'role' ? 'Branch (optional)' : 'Branch'),
                  items: [for (final b in _branches) DropdownMenuItem(value: b.id, child: Text(b.name))],
                  onChanged: (v) => setState(() => _branch = v),
                ),
              ],
              if (_audience == 'role') ...[
                const SizedBox(height: 14),
                DropdownButtonFormField<String>(
                  initialValue: _role,
                  decoration: const InputDecoration(labelText: 'Role'),
                  items: [for (final r in _roles) DropdownMenuItem(value: r.id, child: Text(r.name))],
                  onChanged: (v) => setState(() => _role = v),
                ),
              ],
              const SizedBox(height: 14),
              InkWell(
                onTap: () async {
                  final d = await showDatePicker(context: context, initialDate: DateTime.now().add(const Duration(days: 7)), firstDate: DateTime.now(), lastDate: DateTime.now().add(const Duration(days: 365)));
                  if (d != null) setState(() => _expires = d);
                },
                child: InputDecorator(
                  decoration: InputDecoration(
                    labelText: 'Hide after (optional)',
                    suffixIcon: _expires == null ? const Icon(Icons.event_outlined, size: 18) : IconButton(onPressed: () => setState(() => _expires = null), icon: const Icon(Icons.close, size: 18)),
                  ),
                  child: Text(_expires == null ? 'Never' : DateFormat('d MMM yyyy').format(_expires!)),
                ),
              ),
            ],
          ),
        ),
      ),
      actions: [
        TextButton(onPressed: _saving ? null : () => Navigator.of(context).pop(false), child: const Text('Cancel')),
        FilledButton(onPressed: _saving ? null : _save, child: const Text('Publish')),
      ],
    );
  }
}
