import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/api_client.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import 'notifications_api.dart';

/// Notification centre: every alert, reminder and update with tabs and mark as read.
class NotificationsScreen extends ConsumerStatefulWidget {
  const NotificationsScreen({super.key});

  @override
  ConsumerState<NotificationsScreen> createState() => _NotificationsScreenState();
}

class _NotificationsScreenState extends ConsumerState<NotificationsScreen> {
  static const _tabs = [('all', 'All'), ('unread', 'Unread'), ('alerts', 'Alerts'), ('reminders', 'Reminders')];
  String _tab = 'all';
  List<AppNotification>? _items;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final items = await ref.read(notificationsApiProvider).latest(pageSize: 100, tab: _tab);
      if (mounted) {
        setState(() {
          _items = items;
          _error = null;
        });
      }
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    }
  }

  Future<void> _open(AppNotification n) async {
    final api = ref.read(notificationsApiProvider);
    if (n.unread) {
      await api.markRead(n.id).catchError((_) {});
    }
    if (n.link != null && mounted) context.go(n.link!);
    _load();
  }

  Future<void> _readAll() async {
    await ref.read(notificationsApiProvider).markAllRead();
    _load();
  }

  IconData _icon(AppNotification n) => switch (n.category) {
        'alert' => Icons.warning_amber_rounded,
        'reminder' => Icons.alarm_rounded,
        _ => Icons.info_outline_rounded,
      };

  Color _color(AppNotification n) => switch (n.category) {
        'alert' => n.severity == 'critical' ? AppColors.danger : AppColors.warning,
        'reminder' => AppColors.primary,
        _ => AppColors.info,
      };

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final items = _items;
    return Padding(
      padding: const EdgeInsets.all(24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          PageHeader(
            title: 'Notifications',
            subtitle: 'Alerts, reminders and updates',
            actions: [OutlinedButton.icon(onPressed: _readAll, icon: const Icon(Icons.done_all, size: 18), label: const Text('Mark all as read'))],
          ),
          const SizedBox(height: 14),
          Wrap(
            spacing: 8,
            children: [
              for (final (key, label) in _tabs)
                ChoiceChip(
                  label: Text(label),
                  selected: _tab == key,
                  onSelected: (_) {
                    setState(() {
                      _tab = key;
                      _items = null;
                    });
                    _load();
                  },
                ),
            ],
          ),
          const SizedBox(height: 14),
          Expanded(
            child: _error != null
                ? ErrorView(message: _error!, onRetry: _load)
                : items == null
                    ? const SkeletonList()
                    : items.isEmpty
                        ? const EmptyState(icon: Icons.notifications_none_rounded, title: 'You are all caught up', message: 'New alerts and reminders will appear here.')
                        : ListView.separated(
                            itemCount: items.length,
                            separatorBuilder: (_, _) => const SizedBox(height: 8),
                            itemBuilder: (_, i) {
                              final n = items[i];
                              return HoverCard(
                                onTap: () => _open(n),
                                child: Padding(
                                  padding: const EdgeInsets.all(14),
                                  child: Row(
                                    crossAxisAlignment: CrossAxisAlignment.start,
                                    children: [
                                      Container(
                                        padding: const EdgeInsets.all(8),
                                        decoration: BoxDecoration(color: _color(n).withValues(alpha: 0.15), borderRadius: BorderRadius.circular(10)),
                                        child: Icon(_icon(n), size: 18, color: _color(n)),
                                      ),
                                      const SizedBox(width: 12),
                                      Expanded(
                                        child: Column(
                                          crossAxisAlignment: CrossAxisAlignment.start,
                                          children: [
                                            Text(n.title, style: TextStyle(fontWeight: n.unread ? FontWeight.w700 : FontWeight.w500)),
                                            if (n.body != null) Padding(padding: const EdgeInsets.only(top: 2), child: Text(n.body!, style: TextStyle(color: c.textSecondary, fontSize: 13))),
                                            Padding(padding: const EdgeInsets.only(top: 4), child: Text(timeAgo(n.createdAt), style: TextStyle(color: c.textMuted, fontSize: 12))),
                                          ],
                                        ),
                                      ),
                                      if (n.unread) Container(margin: const EdgeInsets.only(top: 6), width: 8, height: 8, decoration: const BoxDecoration(color: AppColors.primary, shape: BoxShape.circle)),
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
