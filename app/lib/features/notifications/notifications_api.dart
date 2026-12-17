import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/providers.dart';

class AppNotification {
  AppNotification({
    required this.id,
    required this.category,
    required this.kind,
    required this.title,
    required this.createdAt,
    this.severity,
    this.body,
    this.link,
    this.readAt,
  });

  factory AppNotification.fromJson(Map<String, dynamic> json) => AppNotification(
        id: json['id'] as String,
        category: json['category'] as String,
        kind: json['kind'] as String,
        severity: json['severity'] as String?,
        title: json['title'] as String,
        body: json['body'] as String?,
        link: json['link'] as String?,
        readAt: json['read_at'] == null ? null : DateTime.parse(json['read_at'] as String).toLocal(),
        createdAt: DateTime.parse(json['created_at'] as String).toLocal(),
      );

  final String id;
  final String category; // alert, reminder, info
  final String kind;
  final String? severity;
  final String title;
  final String? body;
  final String? link;
  final DateTime? readAt;
  final DateTime createdAt;

  bool get unread => readAt == null;
}

class NotificationsApi {
  NotificationsApi(this._api);

  final ApiClient _api;

  /// Unread totals for the bell: everything, and the alerts among them.
  Future<({int total, int alerts})> unread() async {
    final data = await _api.get('/notifications/unread-count') as Map<String, dynamic>;
    return (total: data['total'] as int, alerts: data['alerts'] as int);
  }

  Future<int> unreadCount() async => (await unread()).total;

  Future<List<AppNotification>> latest({int pageSize = 8, String tab = 'all'}) async {
    final data = await _api.get('/notifications', query: {'page_size': pageSize, 'tab': tab}) as Map<String, dynamic>;
    return (data['items'] as List).map((e) => AppNotification.fromJson(e as Map<String, dynamic>)).toList();
  }

  Future<void> markRead(String id) => _api.post('/notifications/$id/read');

  Future<void> markAllRead() => _api.post('/notifications/read-all');
}

final notificationsApiProvider = Provider<NotificationsApi>((ref) => NotificationsApi(ref.watch(apiClientProvider)));

/// "5 min ago", "Yesterday", "12 Dec".
String timeAgo(DateTime when, {DateTime? now}) {
  final diff = (now ?? DateTime.now()).difference(when);
  if (diff.inSeconds < 60) return 'Just now';
  if (diff.inMinutes < 60) return '${diff.inMinutes} min ago';
  if (diff.inHours < 24) return '${diff.inHours} h ago';
  if (diff.inDays == 1) return 'Yesterday';
  if (diff.inDays < 7) return '${diff.inDays} days ago';
  const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  return '${when.day} ${months[when.month - 1]}';
}
