import 'dart:async';

import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/theme.dart';
import '../../shared/widgets.dart';
import '../alerts/browser_alert_stub.dart' if (dart.library.js_interop) '../alerts/browser_alert_web.dart';
import 'notifications_api.dart';

/// Bell in the top bar. Polls the unread counter every 10 s (ALRT-09: in-app alerts within 10 s)
/// and opens a short panel with the latest notifications.
class NotificationBell extends ConsumerStatefulWidget {
  const NotificationBell({super.key, this.pollEvery = const Duration(seconds: 10)});

  final Duration pollEvery;

  @override
  ConsumerState<NotificationBell> createState() => _NotificationBellState();
}

class _NotificationBellState extends ConsumerState<NotificationBell> {
  Timer? _timer;
  int _unread = 0;
  int? _unreadAlerts;
  final _menu = MenuController();

  @override
  void initState() {
    super.initState();
    _poll();
    _timer = Timer.periodic(widget.pollEvery, (_) => _poll());
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  Future<void> _poll() async {
    try {
      final api = ref.read(notificationsApiProvider);
      final counts = await api.unread();
      if (!mounted) return;
      if (counts.total != _unread) setState(() => _unread = counts.total);
      // ALRT-08: a pop-up for a new alert while the app is open (only for people who allowed browser notifications).
      final previous = _unreadAlerts;
      _unreadAlerts = counts.alerts;
      if (previous != null && counts.alerts > previous && browserAlertPermission() == 'granted') {
        final fresh = await api.latest(pageSize: counts.alerts - previous, tab: 'alerts');
        for (final n in fresh.where((n) => n.unread)) {
          showBrowserAlert(n.title, n.body ?? 'Open DEMPO to see it.');
        }
      }
    } catch (_) {
      // A missed poll is fine; the next one tries again.
    }
  }

  @override
  Widget build(BuildContext context) {
    return MenuAnchor(
      controller: _menu,
      alignmentOffset: const Offset(-300, 8),
      style: MenuStyle(
        padding: const WidgetStatePropertyAll(EdgeInsets.zero),
        shape: WidgetStatePropertyAll(RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppRadius.lg))),
      ),
      menuChildren: [
        _NotificationPanel(
          onChanged: _poll,
          onClose: _menu.close,
        ),
      ],
      builder: (context, controller, _) => IconButton(
        tooltip: _unread == 0 ? 'Notifications' : '$_unread unread notifications',
        onPressed: () => controller.isOpen ? controller.close() : controller.open(),
        icon: Badge(
          isLabelVisible: _unread > 0,
          label: Text(_unread > 99 ? '99+' : '$_unread'),
          backgroundColor: AppColors.danger,
          child: const Icon(Icons.notifications_none_rounded),
        ),
      ),
    );
  }
}

class _NotificationPanel extends ConsumerStatefulWidget {
  const _NotificationPanel({required this.onChanged, required this.onClose});

  final VoidCallback onChanged;
  final VoidCallback onClose;

  @override
  ConsumerState<_NotificationPanel> createState() => _NotificationPanelState();
}

class _NotificationPanelState extends ConsumerState<_NotificationPanel> {
  List<AppNotification>? _items;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final items = await ref.read(notificationsApiProvider).latest();
      if (mounted) setState(() => _items = items);
    } catch (e) {
      if (mounted) setState(() => _error = 'Could not load notifications.');
    }
  }

  Future<void> _markAll() async {
    await ref.read(notificationsApiProvider).markAllRead();
    widget.onChanged();
    await _load();
  }

  Future<void> _open(AppNotification n) async {
    if (n.unread) {
      await ref.read(notificationsApiProvider).markRead(n.id);
      widget.onChanged();
    }
    widget.onClose();
    if (mounted && n.link != null && n.link!.startsWith('/')) context.go(n.link!);
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final items = _items;
    return SizedBox(
      width: 360,
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 14, 8, 8),
            child: Row(
              children: [
                Expanded(child: Text('Notifications', style: context.text.titleSmall?.copyWith(fontWeight: FontWeight.w600))),
                if (items != null && items.any((n) => n.unread))
                  TextButton(onPressed: _markAll, child: const Text('Mark all read')),
              ],
            ),
          ),
          Divider(color: c.border),
          ConstrainedBox(
            constraints: const BoxConstraints(maxHeight: 420),
            child: _error != null
                ? EmptyView(message: _error!, icon: Icons.cloud_off_rounded)
                : items == null
                    ? const Padding(padding: EdgeInsets.all(16), child: SkeletonList(rows: 4, avatar: false))
                    : items.isEmpty
                        ? const EmptyState(
                            compact: true,
                            icon: Icons.notifications_off_outlined,
                            title: 'You are all caught up',
                            message: 'New alerts and reminders will show here.',
                          )
                        : ListView.separated(
                            shrinkWrap: true,
                            padding: const EdgeInsets.symmetric(vertical: 4),
                            itemCount: items.length,
                            separatorBuilder: (_, _) => const SizedBox(height: 2),
                            itemBuilder: (_, i) => _NotificationTile(item: items[i], onTap: () => _open(items[i])),
                          ),
          ),
        ],
      ),
    );
  }
}

class _NotificationTile extends StatelessWidget {
  const _NotificationTile({required this.item, required this.onTap});

  final AppNotification item;
  final VoidCallback onTap;

  (IconData, Color) get _look => switch (item.category) {
        'alert' => (Icons.warning_amber_rounded, item.severity == 'high' ? AppColors.danger : AppColors.warning),
        'reminder' => (Icons.schedule_rounded, AppColors.info),
        _ => (Icons.campaign_outlined, AppColors.primary),
      };

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final (icon, color) = _look;
    return InkWell(
      onTap: onTap,
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Container(
              width: 32,
              height: 32,
              decoration: BoxDecoration(color: color.withValues(alpha: 0.14), shape: BoxShape.circle),
              child: Icon(icon, size: 17, color: color),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    item.title,
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: TextStyle(fontWeight: item.unread ? FontWeight.w600 : FontWeight.w400, color: c.textPrimary),
                  ),
                  if (item.body != null && item.body!.isNotEmpty)
                    Text(item.body!, maxLines: 2, overflow: TextOverflow.ellipsis, style: TextStyle(color: c.textSecondary, fontSize: 13)),
                  const SizedBox(height: 2),
                  Text(timeAgo(item.createdAt), style: TextStyle(color: c.textMuted, fontSize: 12)),
                ],
              ),
            ),
            if (item.unread)
              Container(
                margin: const EdgeInsets.only(top: 6, left: 8),
                width: 8,
                height: 8,
                decoration: const BoxDecoration(color: AppColors.primary, shape: BoxShape.circle),
              ),
          ],
        ),
      ),
    );
  }
}
