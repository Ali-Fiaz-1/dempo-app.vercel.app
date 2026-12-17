import 'package:material_ui/material_ui.dart';

import '../../core/theme.dart';
import '../../shared/widgets.dart';
import '../settings/settings_api.dart';

/// Settings > Alerts: when an alert fires (Annex B.1) and whether critical alerts are e-mailed (ALRT-08).
class AlertSettingsTab extends StatefulWidget {
  const AlertSettingsTab({super.key, required this.settings, required this.onSave});

  final CompanySettings settings;
  final Future<void> Function(Map<String, dynamic> body, String done) onSave;

  @override
  State<AlertSettingsTab> createState() => _AlertSettingsTabState();
}

class _AlertSettingsTabState extends State<AlertSettingsTab> {
  late final _inactivity = TextEditingController(text: '${widget.settings.alertInactivityMinutes}');
  late final _posture = TextEditingController(text: '${widget.settings.alertBadPostureMinutes}');
  late final _drop = TextEditingController(text: '${widget.settings.alertScoreDropPoints}');
  late final _repeat = TextEditingController(text: '${widget.settings.alertRepeatMinutes}');
  late final _overwork = TextEditingController(text: '${widget.settings.alertOverworkMinutes}');
  late bool _email = widget.settings.alertEmailCritical;
  String? _error;

  @override
  void dispose() {
    for (final c in [_inactivity, _posture, _drop, _repeat, _overwork]) {
      c.dispose();
    }
    super.dispose();
  }

  void _save() {
    final values = {
      'alert_inactivity_minutes': (_inactivity, 1, 240),
      'alert_bad_posture_minutes': (_posture, 1, 240),
      'alert_score_drop_points': (_drop, 1, 100),
      'alert_repeat_minutes': (_repeat, 1, 1440),
      'alert_overwork_minutes': (_overwork, 0, 480),
    };
    final body = <String, dynamic>{'alert_email_critical': _email};
    for (final e in values.entries) {
      final n = int.tryParse(e.value.$1.text.trim());
      if (n == null || n < e.value.$2 || n > e.value.$3) {
        setState(() => _error = 'Use whole numbers: ${e.value.$2} to ${e.value.$3} for each limit.');
        return;
      }
      body[e.key] = n;
    }
    setState(() => _error = null);
    widget.onSave(body, 'Alert settings saved.');
  }

  Widget _field(String label, TextEditingController c, String helper) => SizedBox(
        width: 230,
        child: TextField(controller: c, keyboardType: TextInputType.number, decoration: InputDecoration(labelText: label, helperText: helper, helperMaxLines: 2)),
      );

  @override
  Widget build(BuildContext context) {
    return ListView(
      children: [
        SectionCard(
          title: 'When alerts fire',
          subtitle: 'The same alert for the same person is not repeated inside the repeat limit.',
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Wrap(spacing: 16, runSpacing: 16, children: [
                _field('Inactivity (minutes)', _inactivity, 'No movement at the seat. Critical. Default 15.'),
                _field('Bad posture (minutes in a row)', _posture, 'Employee gets advice. Default 10.'),
                _field('Score drop (points)', _drop, 'Below the 7-day average. Default 15.'),
                _field('Repeat limit (minutes)', _repeat, 'Default 30.'),
                _field('Overwork (minutes after shift)', _overwork, 'Still at the seat this long after the shift ends. Default 60.'),
              ]),
              const SizedBox(height: 16),
              SwitchListTile(
                contentPadding: EdgeInsets.zero,
                title: const Text('E-mail critical alerts'),
                subtitle: Text(
                  'Critical alerts are sent by e-mail too. They are only sent once an e-mail server (SMTP) is set up.',
                  style: TextStyle(color: context.colors.textMuted),
                ),
                value: _email,
                onChanged: (v) => setState(() => _email = v),
              ),
              if (_error != null) Text(_error!, style: const TextStyle(color: AppColors.danger)),
              const SizedBox(height: 12),
              FilledButton(onPressed: _save, child: const Text('Save alert settings')),
            ],
          ),
        ),
      ],
    );
  }
}
