import 'package:flutter_test/flutter_test.dart';

import 'package:dempo_app/features/face/face_api.dart';

void main() {
  test('FaceStatus reads the branch rule and enrolment', () {
    final s = FaceStatus.fromJson({'enrolled': true, 'enrolled_at': '2026-12-15T10:00:00Z', 'face_mode': 'face_or_button'});
    expect(s.enrolled, isTrue);
    expect(s.enrolledAt, isNotNull);
    expect(faceModeLabel(s.faceMode), 'Face or button');
    expect(faceModeLabel('face'), 'Face only');
    expect(faceModeLabel('button'), 'Button only');
  });

  test('PunchResult handles a stranger and a recognised person', () {
    final no = PunchResult.fromJson({'recognised': false, 'message': 'Face not recognised.'});
    expect(no.recognised, isFalse);
    expect(no.name, isNull);
    final yes = PunchResult.fromJson({'recognised': true, 'message': 'Welcome, Hira.', 'employee_name': 'Hira', 'action': 'check_in', 'time_local': '09:02'});
    expect(yes.action, 'check_in');
    expect(yes.time, '09:02');
  });

  test('EnrolmentRow reads a row for HR', () {
    final r = EnrolmentRow.fromJson({
      'employee_id': 'x', 'employee_code': 'EMP006', 'employee_name': 'Hira Javed', 'branch_name': 'Lahore', 'face_mode': 'face', 'enrolled': false, 'enrolled_at': null,
    });
    expect(r.enrolled, isFalse);
    expect(r.code, 'EMP006');
  });
}
