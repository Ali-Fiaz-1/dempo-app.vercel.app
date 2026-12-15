import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/providers.dart';

/// What the server says about my face and my branch's rule.
class FaceStatus {
  FaceStatus.fromJson(Map<String, dynamic> j)
      : enrolled = j['enrolled'] as bool,
        enrolledAt = DateTime.tryParse(j['enrolled_at'] as String? ?? '')?.toLocal(),
        faceMode = j['face_mode'] as String;

  final bool enrolled;
  final DateTime? enrolledAt;
  final String faceMode; // button | face_or_button | face
}

class FaceChallenge {
  FaceChallenge.fromJson(Map<String, dynamic> j)
      : id = j['challenge_id'] as String,
        action = j['action'] as String;

  final String id;
  final String action;
}

class VerifyResult {
  VerifyResult.fromJson(Map<String, dynamic> j)
      : matched = j['matched'] as bool,
        token = j['face_token'] as String?,
        message = j['message'] as String;

  final bool matched;
  final String? token;
  final String message;
}

class EnrolmentRow {
  EnrolmentRow.fromJson(Map<String, dynamic> j)
      : employeeId = j['employee_id'] as String,
        code = j['employee_code'] as String,
        name = j['employee_name'] as String,
        branchName = j['branch_name'] as String,
        faceMode = j['face_mode'] as String,
        enrolled = j['enrolled'] as bool,
        enrolledAt = DateTime.tryParse(j['enrolled_at'] as String? ?? '')?.toLocal();

  final String employeeId;
  final String code;
  final String name;
  final String branchName;
  final String faceMode;
  final bool enrolled;
  final DateTime? enrolledAt;
}

class PunchResult {
  PunchResult.fromJson(Map<String, dynamic> j)
      : recognised = j['recognised'] as bool,
        message = j['message'] as String,
        name = j['employee_name'] as String?,
        action = j['action'] as String?,
        time = j['time_local'] as String?;

  final bool recognised;
  final String message;
  final String? name;
  final String? action; // check_in | check_out
  final String? time;
}

String faceModeLabel(String mode) => switch (mode) {
      'face' => 'Face only',
      'face_or_button' => 'Face or button',
      _ => 'Button only',
    };

class FaceApi {
  FaceApi(this._api);

  final ApiClient _api;

  Future<FaceStatus> me() async => FaceStatus.fromJson(await _api.get('/face/me') as Map<String, dynamic>);

  Future<FaceChallenge> challenge() async => FaceChallenge.fromJson(await _api.post('/face/challenge') as Map<String, dynamic>);

  Future<void> enrol(String challengeId, List<List<double>> frames) => _api.post('/face/enrol', data: {'challenge_id': challengeId, 'frames': frames});

  Future<VerifyResult> verify(String challengeId, List<List<double>> frames) async =>
      VerifyResult.fromJson(await _api.post('/face/verify', data: {'challenge_id': challengeId, 'frames': frames}) as Map<String, dynamic>);

  Future<List<EnrolmentRow>> enrolment() async => ((await _api.get('/face/enrolment')) as List).map((e) => EnrolmentRow.fromJson(e as Map<String, dynamic>)).toList();

  Future<void> reset(String employeeId) => _api.delete('/face/$employeeId');

  Future<FaceChallenge> kioskChallenge() async => FaceChallenge.fromJson(await _api.post('/face/kiosk/challenge') as Map<String, dynamic>);

  Future<PunchResult> kioskPunch(String challengeId, List<List<double>> frames) async =>
      PunchResult.fromJson(await _api.post('/face/kiosk/punch', data: {'challenge_id': challengeId, 'frames': frames}) as Map<String, dynamic>);
}

final faceApiProvider = Provider<FaceApi>((ref) => FaceApi(ref.watch(apiClientProvider)));
