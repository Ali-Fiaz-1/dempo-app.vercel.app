import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';

import '../../core/api_client.dart';
import '../../core/providers.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';

class AuditEntry {
  AuditEntry.fromJson(Map<String, dynamic> j)
      : action = j['action'] as String,
        actor = j['actor_email'] as String?,
        entity = j['entity'] as String?,
        ip = j['ip_address'] as String?,
        details = j['details'] as Map<String, dynamic>?,
        at = DateTime.parse(j['created_at'] as String).toLocal();

  final String action;
  final String? actor;
  final String? entity;
  final String? ip;
  final Map<String, dynamic>? details;
  final DateTime at;
}

/// Audit log (AUTH-07): who did what and when. Read only.
class AuditScreen extends ConsumerStatefulWidget {
  const AuditScreen({super.key});

  @override
  ConsumerState<AuditScreen> createState() => _AuditScreenState();
}

class _AuditScreenState extends ConsumerState<AuditScreen> {
  final _action = TextEditingController();
  List<AuditEntry>? _items;
  int _total = 0;
  int _page = 1;
  String? _error;
  static const _size = 25;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _action.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    try {
      final d = await ref.read(apiClientProvider).get('/audit-logs', query: {
        'page': _page,
        'page_size': _size,
        'action': _action.text.trim().isEmpty ? null : _action.text.trim(),
      }) as Map<String, dynamic>;
      if (!mounted) return;
      setState(() {
        _items = (d['items'] as List).map((e) => AuditEntry.fromJson(e as Map<String, dynamic>)).toList();
        _total = d['total'] as int;
        _error = null;
      });
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    }
  }

  String _details(AuditEntry e) {
    final d = e.details;
    if (d == null || d.isEmpty) return '';
    return d.entries.where((x) => x.value != null).take(4).map((x) => '${x.key}: ${x.value}').join('  ·  ');
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final items = _items;
    final pages = (_total / _size).ceil().clamp(1, 9999);
    return Padding(
      padding: const EdgeInsets.all(24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          PageHeader(title: 'Activity history', subtitle: 'Who did what and when · $_total entries'),
          const SizedBox(height: 14),
          SizedBox(
            width: 320,
            child: TextField(
              controller: _action,
              decoration: const InputDecoration(hintText: 'Filter by action, e.g. login', prefixIcon: Icon(Icons.filter_alt_outlined), isDense: true),
              onSubmitted: (_) {
                _page = 1;
                _load();
              },
            ),
          ),
          const SizedBox(height: 14),
          Expanded(
            child: _error != null
                ? ErrorView(message: _error!, onRetry: _load)
                : items == null
                    ? const SkeletonList()
                    : items.isEmpty
                        ? const EmptyState(icon: Icons.history_rounded, title: 'No entries', message: 'Nothing matches this filter.')
                        : ListView.separated(
                            itemCount: items.length,
                            separatorBuilder: (_, _) => Divider(height: 1, color: c.border),
                            itemBuilder: (_, i) {
                              final e = items[i];
                              final extra = _details(e);
                              return Padding(
                                padding: const EdgeInsets.symmetric(vertical: 10),
                                child: Row(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    SizedBox(width: 130, child: Text(DateFormat('d MMM, h:mm:ss a').format(e.at), style: TextStyle(color: c.textMuted, fontSize: 12, fontFeatures: tabularFigures))),
                                    Expanded(
                                      child: Column(
                                        crossAxisAlignment: CrossAxisAlignment.start,
                                        children: [
                                          Text(e.action, style: const TextStyle(fontWeight: FontWeight.w600)),
                                          Text('${e.actor ?? 'System'}${e.entity == null ? '' : '  ·  ${e.entity}'}${e.ip == null ? '' : '  ·  ${e.ip}'}', style: TextStyle(color: c.textSecondary, fontSize: 12)),
                                          if (extra.isNotEmpty) Text(extra, maxLines: 2, overflow: TextOverflow.ellipsis, style: TextStyle(color: c.textMuted, fontSize: 12)),
                                        ],
                                      ),
                                    ),
                                  ],
                                ),
                              );
                            },
                          ),
          ),
          Row(
            mainAxisAlignment: MainAxisAlignment.end,
            children: [
              Text('Page $_page of $pages', style: TextStyle(color: c.textMuted, fontSize: 12)),
              IconButton(
                onPressed: _page > 1
                    ? () {
                        _page--;
                        _load();
                      }
                    : null,
                icon: const Icon(Icons.chevron_left),
              ),
              IconButton(
                onPressed: _page < pages
                    ? () {
                        _page++;
                        _load();
                      }
                    : null,
                icon: const Icon(Icons.chevron_right),
              ),
            ],
          ),
        ],
      ),
    );
  }
}
