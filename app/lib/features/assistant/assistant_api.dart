import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/providers.dart';

/// Something the assistant offers to do. Nothing happens until the person confirms.
class AssistantAction {
  AssistantAction.fromJson(Map<String, dynamic> j)
      : type = j['type'] as String,
        label = j['label'] as String,
        route = j['route'] as String?,
        leaveType = j['leave_type'] as String?,
        start = DateTime.tryParse(j['start_date'] as String? ?? ''),
        end = DateTime.tryParse(j['end_date'] as String? ?? ''),
        reason = j['reason'] as String?;

  final String type; // navigate | apply_leave | check_in | check_out | mark_notifications_read
  final String label;
  final String? route;
  final String? leaveType;
  final DateTime? start;
  final DateTime? end;
  final String? reason;

  /// What the confirm card says, in plain words.
  String get summary => switch (type) {
        'navigate' => 'Open this page.',
        'apply_leave' => 'Send a ${leaveType ?? ''} leave request from ${_d(start)} to ${_d(end)}${reason == null || reason!.isEmpty ? '' : ' (reason: $reason)'}. Your manager or HR will decide.',
        'check_in' => 'Check you in now (manual check-in).',
        'check_out' => 'Check you out now.',
        'mark_notifications_read' => 'Mark all your notifications as read.',
        _ => label,
      };

  static String _d(DateTime? d) => d == null ? '?' : '${d.day.toString().padLeft(2, '0')}/${d.month.toString().padLeft(2, '0')}/${d.year}';
}

class AssistantReply {
  AssistantReply.fromJson(Map<String, dynamic> j)
      : answer = j['answer'] as String,
        mode = j['mode'] as String,
        actions = [for (final a in (j['actions'] as List? ?? const [])) AssistantAction.fromJson(a as Map<String, dynamic>)],
        suggestions = [for (final s in (j['suggestions'] as List? ?? const [])) s as String];

  final String answer;
  final String mode; // claude | guide
  final List<AssistantAction> actions;
  final List<String> suggestions;
}

class AssistantApi {
  AssistantApi(this._api);

  final ApiClient _api;

  Future<AssistantReply> ask(String message, {required List<Map<String, String>> history, required String level, required List<String> routes, String? current}) async =>
      AssistantReply.fromJson(await _api.post('/assistant/chat', data: {
        'message': message,
        'history': history,
        'level': level,
        'visible_routes': routes,
        'current_route': current,
      }) as Map<String, dynamic>);
}

final assistantApiProvider = Provider<AssistantApi>((ref) => AssistantApi(ref.watch(apiClientProvider)));
