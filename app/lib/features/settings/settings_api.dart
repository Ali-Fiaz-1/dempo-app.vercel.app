import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/providers.dart';

class CompanySettings {
  CompanySettings.fromJson(Map<String, dynamic> j)
      : companyName = j['company_name'] as String,
        legalName = j['legal_name'] as String?,
        contactEmail = j['contact_email'] as String?,
        phone = j['phone'] as String?,
        address = j['address'] as String?,
        website = j['website'] as String?,
        logo = j['logo_data_url'] as String?,
        brandColor = j['brand_color'] as String,
        wAttendance = j['weight_attendance'] as int,
        wActive = j['weight_active'] as int,
        wPosture = j['weight_posture'] as int,
        wTasks = j['weight_tasks'] as int,
        alertInactivityMinutes = j['alert_inactivity_minutes'] as int,
        alertBadPostureMinutes = j['alert_bad_posture_minutes'] as int,
        alertScoreDropPoints = j['alert_score_drop_points'] as int,
        alertRepeatMinutes = j['alert_repeat_minutes'] as int,
        alertOverworkMinutes = j['alert_overwork_minutes'] as int,
        alertEmailCritical = j['alert_email_critical'] as bool,
        gamesEnabled = j['games_enabled'] as bool? ?? true,
        weeklyReportEnabled = j['weekly_report_enabled'] as bool? ?? false,
        retentionDays = j['data_retention_days'] as int,
        noticeText = j['monitoring_notice_text'] as String?,
        defaultNotice = j['default_monitoring_notice'] as String? ?? '',
        setupCompleted = j['setup_completed_at'] != null;

  final String companyName;
  final String? legalName;
  final String? contactEmail;
  final String? phone;
  final String? address;
  final String? website;
  final String? logo;
  final String brandColor;
  final int wAttendance;
  final int wActive;
  final int wPosture;
  final int wTasks;
  final int alertInactivityMinutes;
  final int alertBadPostureMinutes;
  final int alertScoreDropPoints;
  final int alertRepeatMinutes;
  final int alertOverworkMinutes;
  final bool alertEmailCritical;
  final bool gamesEnabled;
  final bool weeklyReportEnabled;
  final int retentionDays;
  final String? noticeText;
  final String defaultNotice;
  final bool setupCompleted;
}

class SetupStep {
  SetupStep.fromJson(Map<String, dynamic> j)
      : key = j['key'] as String,
        title = j['title'] as String,
        done = j['done'] as bool,
        count = j['count'] as int;

  final String key;
  final String title;
  final bool done;
  final int count;
}

class SetupStatus {
  SetupStatus.fromJson(Map<String, dynamic> j)
      : completed = j['completed'] as bool,
        steps = (j['steps'] as List).map((e) => SetupStep.fromJson(e as Map<String, dynamic>)).toList();

  final bool completed;
  final List<SetupStep> steps;
}

class SettingsApi {
  SettingsApi(this._api);

  final ApiClient _api;

  Future<CompanySettings> get() async => CompanySettings.fromJson(await _api.get('/settings') as Map<String, dynamic>);

  Future<CompanySettings> update(Map<String, dynamic> body) async =>
      CompanySettings.fromJson(await _api.patch('/settings', data: body) as Map<String, dynamic>);

  Future<SetupStatus> setup() async => SetupStatus.fromJson(await _api.get('/settings/setup') as Map<String, dynamic>);

  Future<SetupStatus> completeSetup() async => SetupStatus.fromJson(await _api.post('/settings/setup/complete') as Map<String, dynamic>);
}

final settingsApiProvider = Provider<SettingsApi>((ref) => SettingsApi(ref.watch(apiClientProvider)));
