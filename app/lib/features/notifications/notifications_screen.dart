import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/api_client.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import 'notifications_api.dart';

final _unreadProvider = FutureProvider.autoDispose<int>((ref) => ref.watch(notificationsApiProvider).unreadCount());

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
    if (!mounted) return;
    ref.invalidate(_unreadProvider);
    if (n.link != null) context.go(n.link!);
    _load();
  }

  Future<void> _readAll() async {
    await ref.read(notificationsApiProvider).markAllRead();
    ref.invalidate(_unreadProvider);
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
    final unread = ref.watch(_unreadProvider).value ?? 0;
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
          SingleChildScrollView(
            scrollDirection: Axis.horizontal,
            child: Row(
              children: [
                for (final (key, label) in _tabs)
                  InkWell(
                    onTap: () {
                      setState(() {
                        _tab = key;
                        _items = null;
                      });
                      _load();
                    },
                    child: Container(
                      padding: const EdgeInsets.symmetric(horizontal: 22, vertical: 12),
                      decoration: BoxDecoration(
                        color: _tab == key ? c.surface : null,
                        border: Border(bottom: BorderSide(width: 3, color: _tab == key ? AppColors.primary : Colors.transparent)),
                      ),
                      child: Text(
                        key == 'unread' && unread > 0 ? '$label ($unread)' : label,
                        style: TextStyle(fontWeight: _tab == key ? FontWeight.w700 : FontWeight.w500, color: _tab == key ? c.textPrimary : c.textSecondary),
                      ),
                    ),
                  ),
              ],
            ),
          ),
          const SizedBox(height: 14),
          Expanded(
            child: _error != null
                ? ErrorView(message: _error!, onRetry: _load)
                : items == null
                    ? const SkeletonList()
                    : items.isEmpty
                        ? const EmptyState(icon: Icons.notifications_none_rounded, title: 'You are all caught up', message: 'New alerts and reminders will appear here.')
                        : Align(
                            alignment: Alignment.topCenter,
                            child: Card(
                              clipBehavior: Clip.antiAlias,
                              child: ListView.separated(
                                shrinkWrap: true,
                                itemCount: items.length,
                                separatorBuilder: (_, _) => const Divider(height: 1),
                                itemBuilder: (_, i) {
                                  final n = items[i];
                                  // On a phone the time goes under the text, so the title keeps the width.
                                  final narrow = MediaQuery.sizeOf(context).width < 600;
                                  final time = Text(timeAgo(n.createdAt), style: TextStyle(color: c.textMuted, fontSize: 12));
                                  return ListTile(
                                    onTap: () => _open(n),
                                    contentPadding: const EdgeInsets.symmetric(horizontal: 18, vertical: 8),
                                    leading: CircleAvatar(radius: 21, backgroundColor: _color(n), child: Icon(_icon(n), size: 20, color: Colors.white)),
                                    title: Text(n.title, style: TextStyle(fontWeight: n.unread ? FontWeight.w700 : FontWeight.w500)),
                                    subtitle: Column(
                                      crossAxisAlignment: CrossAxisAlignment.start,
                                      children: [
                                        if (n.body != null) Text(n.body!, style: TextStyle(color: c.textSecondary, fontSize: 13)),
                                        if (narrow) time,
                                      ],
                                    ),
                                    trailing: Row(
                                      mainAxisSize: MainAxisSize.min,
                                      children: [
                                        if (!narrow) time,
                                        if (n.unread) Container(margin: const EdgeInsets.only(left: 8), width: 8, height: 8, decoration: const BoxDecoration(color: AppColors.primary, shape: BoxShape.circle)),
                                        Icon(Icons.chevron_right_rounded, color: c.textMuted),
                                      ],
                                    ),
                                  );
                                },
                              ),
                            ),
                          ),
          ),
        ],
      ),
    );
  }
}
