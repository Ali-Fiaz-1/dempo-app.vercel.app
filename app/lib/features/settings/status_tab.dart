import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/providers.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';

/// "System status" tab: is the server healthy, did the scheduler run, which services are on, and the latest errors with their ids.
class StatusTab extends ConsumerStatefulWidget {
  const StatusTab({super.key});

  @override
  ConsumerState<StatusTab> createState() => _StatusTabState();
}

class _StatusTabState extends ConsumerState<StatusTab> {
  Map<String, dynamic>? _data;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() => _error = null);
    try {
      final d = await ref.read(apiClientProvider).get('/system/status') as Map<String, dynamic>;
      if (mounted) setState(() => _data = d);
    } catch (e) {
      if (mounted) setState(() => _error = friendlyError(e));
    }
  }

  String _ago(Object? minutes) {
    if (minutes == null) return 'never';
    final m = minutes as int;
    if (m < 60) return '$m min ago';
    if (m < 2880) return '${m ~/ 60} h ago';
    return '${m ~/ 1440} days ago';
  }

  Widget _line(String label, String value, {bool? good}) {
    final c = context.colors;
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: Row(
        children: [
          Icon(good == null ? Icons.circle_outlined : (good ? Icons.check_circle : Icons.error), size: 18, color: good == null ? c.textMuted : (good ? AppColors.accent : AppColors.danger)),
          const SizedBox(width: 10),
          SizedBox(width: 190, child: Text(label, style: TextStyle(color: c.textSecondary))),
          Expanded(child: Text(value, style: const TextStyle(fontWeight: FontWeight.w600))),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    if (_error != null) return ErrorView(message: _error!, onRetry: _load);
    final d = _data;
    if (d == null) return const SkeletonList();
    final sch = d['scheduler'] as Map<String, dynamic>;
    final svc = d['services'] as Map<String, dynamic>;
    final err = d['errors'] as Map<String, dynamic>;
    final recent = (err['recent'] as List).cast<Map<String, dynamic>>();
    final time = DateFormat('d MMM h:mm:ss a');
    return ListView(
      children: [
        Row(
          children: [
            Text('Version ${d['version']} · ${d['environment']}', style: TextStyle(color: context.colors.textSecondary)),
            const Spacer(),
            OutlinedButton.icon(onPressed: _load, icon: const Icon(Icons.refresh, size: 18), label: const Text('Refresh')),
          ],
        ),
        const SizedBox(height: 12),
        SectionCard(
          title: 'Server',
          child: Column(children: [
            _line('Database', d['database'] == 'ok' ? 'Working' : 'Problem', good: d['database'] == 'ok'),
            _line('Five-minute job', 'Last ran ${_ago(sch['minutes_since_tick'])}', good: !(sch['tick_late'] as bool)),
            _line('Nightly job', 'Last ran ${_ago(sch['minutes_since_nightly'])}', good: !(sch['nightly_late'] as bool)),
          ]),
        ),
        const SizedBox(height: 16),
        SectionCard(
          title: 'Services',
          child: Column(children: [
            _line('Email', (svc['email'] as bool) ? 'On' : 'Not set up (links are only written to the server log)', good: svc['email'] as bool),
            _line('Push notifications', (svc['push'] as bool) ? 'On' : 'Off', good: svc['push'] as bool),
            _line('AI service', (svc['ai_service'] as bool) ? 'Connected' : 'Not connected', good: svc['ai_service'] as bool),
            _line('Error tracking (Sentry)', (svc['error_tracking'] as bool) ? 'On' : 'Off (errors are still listed below)'),
          ]),
        ),
        const SizedBox(height: 16),
        SectionCard(
          title: 'Errors since the server started: ${err['since_start']}',
          subtitle: 'People see an error code on screen. Match it here.',
          child: recent.isEmpty
              ? const Text('No errors.')
              : Column(children: [
                  for (final e in recent)
                    ListTile(
                      dense: true,
                      leading: const Icon(Icons.bug_report_outlined),
                      title: Text('${e['id']} · ${e['type']}'),
                      subtitle: Text('${e['method']} ${e['path']} · ${time.format(DateTime.parse(e['at'] as String).toLocal())}'),
                    ),
                ]),
        ),
        const SizedBox(height: 12),
        Text(d['note'] as String, style: TextStyle(color: context.colors.textMuted, fontSize: 12)),
      ],
    );
  }
}
