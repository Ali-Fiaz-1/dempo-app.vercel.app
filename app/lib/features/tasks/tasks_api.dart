import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/providers.dart';

const taskColumns = ['todo', 'in_progress', 'review', 'done'];

String taskStatusLabel(String s) => switch (s) {
      'todo' => 'To do',
      'in_progress' => 'In progress',
      'review' => 'In review',
      'done' => 'Done',
      _ => s,
    };

class TaskComment {
  TaskComment.fromJson(Map<String, dynamic> j)
      : body = j['body'] as String,
        author = (j['author'] as Map?)?['full_name'] as String?,
        createdAt = DateTime.tryParse(j['created_at'] as String? ?? '');

  final String body;
  final String? author;
  final DateTime? createdAt;
}

class Task {
  Task.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        title = j['title'] as String,
        description = j['description'] as String?,
        priority = j['priority'] as String,
        status = j['status'] as String,
        dueAt = DateTime.parse(j['due_at'] as String).toLocal(),
        overdue = j['is_overdue'] as bool,
        onTime = j['completed_on_time'] as bool?,
        assigneeId = (j['assignee'] as Map)['id'] as String,
        assigneeName = (j['assignee'] as Map)['full_name'] as String,
        createdBy = (j['created_by'] as Map?)?['full_name'] as String?,
        commentCount = j['comment_count'] as int? ?? 0,
        allowedMoves = (j['allowed_moves'] as List).cast<String>(),
        canEdit = j['can_edit'] as bool,
        comments = ((j['comments'] as List?) ?? const []).map((e) => TaskComment.fromJson(e as Map<String, dynamic>)).toList();

  final String id;
  final String title;
  final String? description;
  final String priority;
  final String status;
  final DateTime dueAt;
  final bool overdue;
  final bool? onTime;
  final String assigneeId;
  final String assigneeName;
  final String? createdBy;
  final int commentCount;
  final List<String> allowedMoves;
  final bool canEdit;
  final List<TaskComment> comments;
}

class TasksApi {
  TasksApi(this._api);

  final ApiClient _api;

  Future<List<Task>> list({bool mine = false, String? search, String? priority}) async {
    final d = await _api.get('/tasks', query: {'mine': mine ? true : null, 'search': search, 'priority': priority, 'page_size': 100}) as Map<String, dynamic>;
    return (d['items'] as List).map((e) => Task.fromJson(e as Map<String, dynamic>)).toList();
  }

  Future<Task> get(String id) async => Task.fromJson(await _api.get('/tasks/$id') as Map<String, dynamic>);

  Future<void> create({required String title, String? description, required String assigneeId, required DateTime dueAt, required String priority}) =>
      _api.post('/tasks', data: {
        'title': title,
        'description': (description ?? '').isEmpty ? null : description,
        'assignee_id': assigneeId,
        'due_at': dueAt.toIso8601String().split('.').first,
        'priority': priority,
      });

  Future<void> update(String id, Map<String, dynamic> body) => _api.patch('/tasks/$id', data: body);

  Future<void> move(String id, String to, {String? comment}) => _api.post('/tasks/$id/move', data: {'to': to, 'comment': (comment ?? '').isEmpty ? null : comment});

  Future<void> comment(String id, String body) => _api.post('/tasks/$id/comments', data: {'body': body});

  Future<void> delete(String id) => _api.delete('/tasks/$id');
}

final tasksApiProvider = Provider<TasksApi>((ref) => TasksApi(ref.watch(apiClientProvider)));
