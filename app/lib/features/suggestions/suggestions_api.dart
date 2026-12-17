import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/providers.dart';
import '../../core/theme.dart';

const suggestionStatuses = {'new': 'New', 'accepted': 'Accepted', 'dismissed': 'Dismissed', 'done': 'Done'};

Color priorityColor(String p) => switch (p) {
      'high' => AppColors.danger,
      'medium' => AppColors.warning,
      _ => AppColors.info,
    };

class Suggestion {
  Suggestion.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        rule = j['rule'] as int,
        priority = j['priority'] as String,
        title = j['title'] as String,
        evidence = (j['evidence'] as List).cast<String>(),
        action = j['action'] as String,
        employeeName = j['employee_name'] as String?,
        branchName = j['branch_name'] as String,
        status = j['status'] as String,
        note = j['note'] as String?,
        history = (j['history'] as List).cast<Map<String, dynamic>>(),
        createdAt = DateTime.parse('${j['created_at']}Z').toLocal();

  final String id;
  final int rule;
  final String priority;
  final String title;
  final List<String> evidence;
  final String action;
  final String? employeeName;
  final String branchName;
  final String status;
  final String? note;
  final List<Map<String, dynamic>> history;
  final DateTime createdAt;
}

class SuggestionPage {
  SuggestionPage(this.items, this.total, this.newCount);

  final List<Suggestion> items;
  final int total;
  final int newCount;
}

class Prediction {
  Prediction.fromJson(Map<String, dynamic> j)
      : enoughData = j['enough_data'] as bool,
        days = j['days'] as int,
        needed = j['needed'] as int,
        label = j['label'] as String?,
        expected = (j['expected'] as num?)?.toDouble();

  final bool enoughData;
  final int days;
  final int needed;
  final String? label;
  final double? expected;
}

class Webhook {
  Webhook.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        name = j['name'] as String,
        url = j['url'] as String,
        events = (j['events'] as List).cast<String>(),
        isActive = j['is_active'] as bool,
        lastStatus = j['last_status'] as String?,
        secret = j['secret'] as String?;

  final String id;
  final String name;
  final String url;
  final List<String> events;
  final bool isActive;
  final String? lastStatus;
  final String? secret;
}

class SuggestionsApi {
  SuggestionsApi(this._api);

  final ApiClient _api;

  Future<SuggestionPage> list({String? status, int page = 1}) async {
    final data = await _api.get('/suggestions', query: {'status': ?status, 'page': page, 'size': 25}) as Map<String, dynamic>;
    return SuggestionPage((data['items'] as List).map((e) => Suggestion.fromJson(e as Map<String, dynamic>)).toList(), data['total'] as int, data['new'] as int);
  }

  Future<int> run() async => (await _api.post('/suggestions/run') as Map<String, dynamic>)['created'] as int;

  Future<Suggestion> setStatus(String id, String status, String? note) async =>
      Suggestion.fromJson(await _api.post('/suggestions/$id/status', data: {'status': status, 'note': ?note}) as Map<String, dynamic>);

  Future<Prediction> myPrediction() async => Prediction.fromJson(await _api.get('/suggestions/prediction/me') as Map<String, dynamic>);

  Future<List<Webhook>> webhooks() async => ((await _api.get('/webhooks')) as List).map((e) => Webhook.fromJson(e as Map<String, dynamic>)).toList();

  Future<Webhook> addWebhook(String name, String url, List<String> events) async =>
      Webhook.fromJson(await _api.post('/webhooks', data: {'name': name, 'url': url, 'events': events}) as Map<String, dynamic>);

  Future<void> setWebhookActive(Webhook h, bool active) =>
      _api.put('/webhooks/${h.id}', data: {'name': h.name, 'url': h.url, 'events': h.events, 'is_active': active});

  Future<Webhook> testWebhook(String id) async => Webhook.fromJson(await _api.post('/webhooks/$id/test') as Map<String, dynamic>);

  Future<void> deleteWebhook(String id) => _api.delete('/webhooks/$id');
}

final suggestionsApiProvider = Provider<SuggestionsApi>((ref) => SuggestionsApi(ref.watch(apiClientProvider)));
