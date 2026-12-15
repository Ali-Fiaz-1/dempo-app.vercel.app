import 'package:flutter_test/flutter_test.dart';

import 'package:dempo_app/features/account/account_api.dart';
import 'package:dempo_app/features/shell/navigation.dart';

void main() {
  test('password rules match the server', () {
    expect(passwordProblem('short1A'), isNotNull);
    expect(passwordProblem('alllowercase1'), contains('upper'));
    expect(passwordProblem('ALLUPPERCASE1'), contains('lower'));
    expect(passwordProblem('NoNumbersHere'), contains('number'));
    expect(passwordProblem('Strong1Password'), isNull);
  });

  test('users and settings pages are ready, not coming soon', () {
    expect(allNavItems.firstWhere((i) => i.path == '/users').ready, isTrue);
    expect(allNavItems.firstWhere((i) => i.path == '/settings').ready, isTrue);
  });
}
