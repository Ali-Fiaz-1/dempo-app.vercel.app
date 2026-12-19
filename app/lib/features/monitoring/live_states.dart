import 'package:material_ui/material_ui.dart';

import '../../core/theme.dart';

const _grey = Color(0xFF8A97AB);

/// Label and colour of each live state (DASH-04).
(String, Color) liveState(String state) => switch (state) {
      'working' => ('Working', AppColors.accent),
      'idle' => ('Short break', AppColors.warning),
      'inactive' => ('No activity', AppColors.danger),
      'absent' => ('Absent', AppColors.danger),
      'present' => ('Checked in', AppColors.info),
      'on_leave' => ('On leave', AppColors.purple),
      'checked_out' => ('Checked out', _grey),
      'not_started' => ('Not started', _grey),
      'off' => ('Day off', _grey),
      _ => (state, _grey),
    };

const liveStateOrder = ['working', 'idle', 'inactive', 'present', 'absent', 'not_started', 'on_leave', 'checked_out', 'off'];

/// "for 12 min", "for 2 h 5 min"
String sinceText(DateTime? since, DateTime now) {
  if (since == null) return '';
  final m = now.difference(since).inMinutes;
  if (m < 1) return 'just now';
  if (m < 60) return 'for $m min';
  return 'for ${m ~/ 60} h${m % 60 == 0 ? '' : ' ${m % 60} min'}';
}
