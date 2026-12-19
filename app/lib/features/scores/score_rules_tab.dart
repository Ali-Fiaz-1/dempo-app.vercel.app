import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import 'scores_api.dart';

/// SCOR-02: weights, bands, the low-performer limit and the goal, valid from a chosen date. Saved scores keep their
/// old values until "Work out again" re-scores a range.
class ScoreRulesTab extends ConsumerStatefulWidget {
  const ScoreRulesTab({super.key});

  @override
  ConsumerState<ScoreRulesTab> createState() => _ScoreRulesTabState();
}

class _ScoreRulesTabState extends ConsumerState<ScoreRulesTab> {
  List<ScoreRule>? _rules;
  Object? _error;
  bool _busy = false;

  final Map<String, double> _w = {'attendance': 25, 'active': 35, 'posture': 15, 'tasks': 25};
  final _excellent = TextEditingController(text: '85');
  final _good = TextEditingController(text: '70');
  final _needs = TextEditingController(text: '50');
  final _low = TextEditingController(text: '70');
  final _goal = TextEditingController(text: '80');
  DateTime _from = DateUtils.dateOnly(DateTime.now());
  DateTimeRange? _recalc;

  static const _labels = {
    'attendance': ('Attendance', 'Minutes present inside the shift'),
    'active': ('Active time', 'Working minutes seen by the camera'),
    'posture': ('Posture', 'Good posture minutes'),
    'tasks': ('Tasks', 'Tasks finished on time'),
  };

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    for (final c in [_excellent, _good, _needs, _low, _goal]) {
      c.dispose();
    }
    super.dispose();
  }

  Future<void> _load() async {
    try {
      final rules = await ref.read(scoresApiProvider).rules();
      final today = DateUtils.dateOnly(DateTime.now());
      final current = rules.firstWhere((r) => !r.effectiveFrom.isAfter(today), orElse: () => rules.last);
      setState(() {
        _rules = rules;
        _error = null;
        current.weights.forEach((k, v) => _w[k] = v.toDouble());
        _excellent.text = current.excellent.toStringAsFixed(0);
        _good.text = current.good.toStringAsFixed(0);
        _needs.text = current.needsImprovement.toStringAsFixed(0);
        _low.text = current.lowPerformerBelow.toStringAsFixed(0);
        _goal.text = current.goal.toStringAsFixed(0);
      });
    } catch (e) {
      setState(() => _error = e);
    }
  }

  int get _total => _w.values.fold(0, (a, b) => a + b.round());

  Future<void> _save() async {
    final numbers = [_excellent, _good, _needs, _low, _goal].map((c) => double.tryParse(c.text.trim())).toList();
    if (numbers.any((n) => n == null || n < 1 || n > 100)) {
      AppToast.show(context, 'Bands, limit and goal must be numbers from 1 to 100.', kind: ToastKind.error);
      return;
    }
    setState(() => _busy = true);
    try {
      await ref.read(scoresApiProvider).saveRule({
        'effective_from': DateFormat('yyyy-MM-dd').format(_from),
        'weight_attendance': _w['attendance']!.round(),
        'weight_active': _w['active']!.round(),
        'weight_posture': _w['posture']!.round(),
        'weight_tasks': _w['tasks']!.round(),
        'band_excellent': numbers[0],
        'band_good': numbers[1],
        'band_needs_improvement': numbers[2],
        'low_performer_below': numbers[3],
        'goal_score': numbers[4],
      });
      if (mounted) AppToast.show(context, 'Scoring rules saved from ${DateFormat('d MMM y').format(_from)}.', kind: ToastKind.success);
      await _load();
    } catch (e) {
      if (mounted) AppToast.show(context, friendlyError(e), kind: ToastKind.error);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _recalculate() async {
    final range = _recalc;
    if (range == null) return;
    setState(() => _busy = true);
    try {
      final n = await ref.read(scoresApiProvider).recalculate(range.start, range.end);
      if (mounted) AppToast.show(context, '$n scores worked out again.', kind: ToastKind.success);
    } catch (e) {
      if (mounted) AppToast.show(context, friendlyError(e), kind: ToastKind.error);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _delete(ScoreRule rule) async {
    setState(() => _busy = true);
    try {
      await ref.read(scoresApiProvider).deleteRule(rule.id!);
      await _load();
    } catch (e) {
      if (mounted) AppToast.show(context, friendlyError(e), kind: ToastKind.error);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Widget _number(String label, TextEditingController c, {String? helper}) => SizedBox(
        width: 200,
        child: TextField(
          controller: c,
          keyboardType: TextInputType.number,
          decoration: InputDecoration(labelText: label, helperText: helper),
        ),
      );

  @override
  Widget build(BuildContext context) {
    if (_error != null) return ErrorView(message: friendlyError(_error!), onRetry: _load);
    if (_rules == null) return const Center(child: CircularProgressIndicator());
    final ok = _total == 100;
    final muted = TextStyle(color: context.colors.textMuted, fontSize: 12);
    return ListView(
      children: [
        SectionCard(
          title: 'Efficiency score rules',
          subtitle: 'The parts must add up to 100. Changes apply from the date you choose; older scores change only when you work them out again.',
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              for (final e in _labels.entries)
                Padding(
                  padding: const EdgeInsets.only(bottom: 6),
                  child: Row(children: [
                    SizedBox(
                      width: 200,
                      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        Text(e.value.$1, style: const TextStyle(fontWeight: FontWeight.w600)),
                        Text(e.value.$2, style: muted),
                      ]),
                    ),
                    Expanded(child: Slider(value: _w[e.key]!, min: 0, max: 100, divisions: 100, onChanged: (v) => setState(() => _w[e.key] = v))),
                    SizedBox(width: 48, child: Text('${_w[e.key]!.round()}%', textAlign: TextAlign.end, style: const TextStyle(fontFeatures: tabularFigures))),
                  ]),
                ),
              Row(children: [
                AppBadge('Total $_total%', color: ok ? AppColors.accent : AppColors.danger),
                const SizedBox(width: 12),
                if (!ok) Text('Change the sliders until the total is 100.', style: TextStyle(color: context.colors.textSecondary)),
              ]),
              const SizedBox(height: 20),
              Text('Bands, low performers and goal', style: TextStyle(fontWeight: FontWeight.w600, color: context.colors.textPrimary)),
              const SizedBox(height: 12),
              Wrap(spacing: 16, runSpacing: 16, children: [
                _number('Excellent from', _excellent),
                _number('Good from', _good),
                _number('Needs improvement from', _needs, helper: 'Below: Low'),
                _number('Low performer below', _low),
                _number('Monthly goal', _goal),
              ]),
              const SizedBox(height: 20),
              Wrap(spacing: 10, runSpacing: 10, crossAxisAlignment: WrapCrossAlignment.center, children: [
                OutlinedButton.icon(
                  icon: const Icon(Icons.event_outlined, size: 16),
                  label: Text('Apply from ${DateFormat('d MMM y').format(_from)}'),
                  onPressed: () async {
                    final d = await showDatePicker(context: context, initialDate: _from, firstDate: DateTime(2025), lastDate: DateTime(2030));
                    if (d != null) setState(() => _from = d);
                  },
                ),
                FilledButton(onPressed: ok && !_busy ? _save : null, child: const Text('Save rules')),
                TextButton(
                  onPressed: () => setState(() {
                    _w
                      ..['attendance'] = 25
                      ..['active'] = 35
                      ..['posture'] = 15
                      ..['tasks'] = 25;
                    _excellent.text = '85';
                    _good.text = '70';
                    _needs.text = '50';
                    _low.text = '70';
                    _goal.text = '80';
                  }),
                  child: const Text('Reset to default'),
                ),
              ]),
            ],
          ),
        ),
        const SizedBox(height: 16),
        SectionCard(
          title: 'Work out again',
          subtitle: 'Work out scores again for past days (up to 3 months), using the rules that were valid on each day',
          child: Wrap(spacing: 10, runSpacing: 10, crossAxisAlignment: WrapCrossAlignment.center, children: [
            OutlinedButton.icon(
              icon: const Icon(Icons.date_range_outlined, size: 16),
              label: Text(_recalc == null
                  ? 'Choose dates'
                  : '${DateFormat('d MMM').format(_recalc!.start)} – ${DateFormat('d MMM y').format(_recalc!.end)}'),
              onPressed: () async {
                final r = await showDateRangePicker(context: context, firstDate: DateTime(2025), lastDate: DateTime.now());
                if (r != null) setState(() => _recalc = r);
              },
            ),
            FilledButton.tonal(onPressed: _recalc != null && !_busy ? _recalculate : null, child: const Text('Work out again')),
          ]),
        ),
        const SizedBox(height: 16),
        SectionCard(
          title: 'Rule history',
          child: Column(children: [
            for (final r in _rules!)
              ListTile(
                contentPadding: EdgeInsets.zero,
                title: Text('From ${DateFormat('d MMM y').format(r.effectiveFrom)}'),
                subtitle: Text(
                  'Weights ${r.weights['attendance']}/${r.weights['active']}/${r.weights['posture']}/${r.weights['tasks']} · '
                  'bands ${r.excellent.toStringAsFixed(0)}/${r.good.toStringAsFixed(0)}/${r.needsImprovement.toStringAsFixed(0)} · '
                  'low below ${r.lowPerformerBelow.toStringAsFixed(0)} · goal ${r.goal.toStringAsFixed(0)}',
                ),
                trailing: r.id == null || _rules!.length == 1
                    ? null
                    : IconButton(tooltip: 'Remove', icon: const Icon(Icons.delete_outline), onPressed: _busy ? null : () => _delete(r)),
              ),
          ]),
        ),
      ],
    );
  }
}
