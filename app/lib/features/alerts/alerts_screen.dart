import 'dart:convert';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import '../notifications/notifications_api.dart' show timeAgo;
import 'alerts_api.dart';
import 'browser_alert_stub.dart' if (dart.library.js_interop) 'browser_alert_web.dart';
import 'push_stub.dart' if (dart.library.js_interop) 'push_web.dart';

/// ALRT-07: alert history with filters (type, severity, date, employee) and Acknowledge (who and when are stored).
class AlertsScreen extends ConsumerStatefulWidget {
  const AlertsScreen({super.key});

  @override
  ConsumerState<AlertsScreen> createState() => _AlertsScreenState();
}

class _AlertsScreenState extends ConsumerState<AlertsScreen> {
  String? _kind;
  String? _severity;
  String _status = 'all'; // all | open | done
  DateTimeRange? _range;
  String? _employeeId;
  String? _employeeName;
  int _page = 1;
  late Future<AlertPage> _future;
  String _permission = browserAlertPermission();

  @override
  void initState() {
    super.initState();
    _future = _load();
  }

  Future<AlertPage> _load() => ref.read(alertsApiProvider).history(
        kind: _kind,
        severity: _severity,
        employeeId: _employeeId,
        acknowledged: switch (_status) {
          'open' => false,
          'done' => true,
          _ => null,
        },
        range: _range,
        page: _page,
      );

  void _reload({bool firstPage = true}) {
    if (firstPage) _page = 1;
    setState(() {
      _future = _load();
    });
  }

  Future<void> _acknowledge(AppAlert alert) async {
    try {
      await ref.read(alertsApiProvider).acknowledge(alert.id);
      _reload(firstPage: false);
    } catch (e) {
      if (mounted) showMessage(context, friendlyError(e), error: true);
    }
  }

  Future<void> _pickRange() async {
    final picked = await showDateRangePicker(context: context, firstDate: DateTime(2025), lastDate: DateTime.now().add(const Duration(days: 1)), initialDateRange: _range);
    if (picked != null) {
      _range = picked;
      _reload();
    }
  }

  @override
  Widget build(BuildContext context) {
    final muted = TextStyle(color: context.colors.textMuted, fontSize: 12);
    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        PageHeader(
          title: 'Alerts',
          subtitle: 'Inactivity, posture, score drops, cameras, restricted areas, lateness and overwork',
          actions: [IconButton(tooltip: 'Refresh', onPressed: _reload, icon: const Icon(Icons.refresh_rounded))],
        ),
        const SizedBox(height: 12),
        _PushCard(
          fallback: browserAlertsSupported() && _permission != 'granted'
              ? Padding(
                  padding: const EdgeInsets.only(bottom: 12),
                  child: SectionCard(
                    title: 'Browser notifications',
                    subtitle: _permission == 'denied'
                        ? 'Notifications are blocked for this site. Allow them in the browser settings to get alerts as pop-ups.'
                        : 'Get a pop-up when a new alert arrives while DEMPO is open in this browser.',
                    child: _permission == 'denied'
                        ? const SizedBox.shrink()
                        : Align(
                            alignment: Alignment.centerLeft,
                            child: FilledButton.icon(
                              icon: const Icon(Icons.notifications_active_outlined),
                              label: const Text('Turn on'),
                              onPressed: () async {
                                final result = await requestBrowserAlertPermission();
                                if (mounted) setState(() => _permission = result);
                              },
                            ),
                          ),
                  ),
                )
              : const SizedBox.shrink(),
        ),
        Wrap(
          spacing: 10,
          runSpacing: 10,
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            _Filter(
              label: 'Type',
              value: _kind,
              options: alertKinds,
              onChanged: (v) {
                _kind = v;
                _reload();
              },
            ),
            _Filter(
              label: 'Severity',
              value: _severity,
              options: alertSeverities,
              onChanged: (v) {
                _severity = v;
                _reload();
              },
            ),
            SegmentedButton<String>(
              segments: const [
                ButtonSegment(value: 'all', label: Text('All')),
                ButtonSegment(value: 'open', label: Text('Open')),
                ButtonSegment(value: 'done', label: Text('Done')),
              ],
              selected: {_status},
              showSelectedIcon: false,
              onSelectionChanged: (s) {
                _status = s.first;
                _reload();
              },
            ),
            OutlinedButton.icon(
              style: kFilterButton,
              icon: const Icon(Icons.date_range_outlined, size: 16),
              label: Text(_range == null ? 'Any date' : '${DateFormat('d MMM').format(_range!.start)} – ${DateFormat('d MMM').format(_range!.end)}'),
              onPressed: _pickRange,
            ),
            if (_range != null)
              TextButton(
                onPressed: () {
                  _range = null;
                  _reload();
                },
                child: const Text('Clear dates'),
              ),
            if (_employeeId != null)
              InputChip(
                label: Text(_employeeName ?? 'Employee'),
                onDeleted: () {
                  _employeeId = _employeeName = null;
                  _reload();
                },
              ),
          ],
        ),
        const SizedBox(height: 16),
        FutureBuilder<AlertPage>(
          future: _future,
          builder: (context, snap) {
            if (snap.hasError) return ErrorView(message: friendlyError(snap.error!), onRetry: _reload);
            if (!snap.hasData) return const Padding(padding: EdgeInsets.all(40), child: Center(child: CircularProgressIndicator()));
            final data = snap.data!;
            if (data.items.isEmpty) return const EmptyView(message: 'No alerts match. That is good news.', icon: Icons.verified_outlined);
            final pages = (data.total / 25).ceil();
            return Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                for (final a in data.items)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 10),
                    child: _AlertCard(
                      alert: a,
                      onAcknowledge: () => _acknowledge(a),
                      onEmployee: a.employeeId == null
                          ? null
                          : () {
                              _employeeId = a.employeeId;
                              _employeeName = a.employeeName;
                              _reload();
                            },
                    ),
                  ),
                if (pages > 1)
                  Row(mainAxisAlignment: MainAxisAlignment.center, children: [
                    IconButton(
                      onPressed: _page > 1
                          ? () {
                              _page--;
                              _reload(firstPage: false);
                            }
                          : null,
                      icon: const Icon(Icons.chevron_left_rounded),
                    ),
                    Text('Page $_page of $pages · ${data.total} alerts', style: muted),
                    IconButton(
                      onPressed: _page < pages
                          ? () {
                              _page++;
                              _reload(firstPage: false);
                            }
                          : null,
                      icon: const Icon(Icons.chevron_right_rounded),
                    ),
                  ]),
              ],
            );
          },
        ),
      ],
    );
  }
}

class _Filter extends StatelessWidget {
  const _Filter({required this.label, required this.value, required this.options, required this.onChanged});

  final String label;
  final String? value;
  final Map<String, String> options;
  final ValueChanged<String?> onChanged;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: 190,
      child: DropdownButtonFormField<String?>(
        initialValue: value,
        isExpanded: true,
        decoration: InputDecoration(labelText: label, isDense: true),
        items: [
          const DropdownMenuItem<String?>(value: null, child: Text('All')),
          for (final e in options.entries) DropdownMenuItem<String?>(value: e.key, child: Text(e.value)),
        ],
        onChanged: onChanged,
      ),
    );
  }
}

class _AlertCard extends StatelessWidget {
  const _AlertCard({required this.alert, required this.onAcknowledge, this.onEmployee});

  final AppAlert alert;
  final VoidCallback onAcknowledge;
  final VoidCallback? onEmployee;

  @override
  Widget build(BuildContext context) {
    final color = severityColor(alert.severity);
    final c = context.colors;
    return Container(
      clipBehavior: Clip.antiAlias,
      decoration: BoxDecoration(
        color: c.surface,
        borderRadius: BorderRadius.circular(AppRadius.lg),
        border: Border.all(color: c.border),
      ),
      child: IntrinsicHeight(
        child: Row(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Container(width: 4, color: color),
          Expanded(child: Padding(padding: const EdgeInsets.all(14), child: _body(context, color, c))),
        ]),
      ),
    );
  }

  Widget _body(BuildContext context, Color color, AppPalette c) {
    return Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(alertIcon(alert.kind), color: color),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Wrap(spacing: 8, runSpacing: 4, crossAxisAlignment: WrapCrossAlignment.center, children: [
                  Text(alert.title, style: const TextStyle(fontWeight: FontWeight.w600)),
                  AppBadge(alertSeverities[alert.severity] ?? alert.severity, color: color),
                  AppBadge(alert.kindLabel, color: c.textMuted, dot: false),
                ]),
                if (alert.body != null) ...[
                  const SizedBox(height: 4),
                  Text(alert.body!, style: TextStyle(color: c.textSecondary)),
                ],
                const SizedBox(height: 6),
                Wrap(spacing: 12, children: [
                  Tooltip(
                    message: DateFormat('EEE d MMM y, h:mm a').format(alert.triggeredAt),
                    child: Text(timeAgo(alert.triggeredAt), style: TextStyle(color: c.textMuted, fontSize: 12)),
                  ),
                  if (alert.branchName != null) Text(alert.branchName!, style: TextStyle(color: c.textMuted, fontSize: 12)),
                  if (alert.employeeName != null && onEmployee != null)
                    InkWell(
                      onTap: onEmployee,
                      child: Text('Only ${alert.employeeName}', style: const TextStyle(color: AppColors.primary, fontSize: 12)),
                    ),
                ]),
              ],
            ),
          ),
          const SizedBox(width: 12),
          if (alert.acknowledged)
            Column(crossAxisAlignment: CrossAxisAlignment.end, children: [
              const AppBadge('Seen', color: AppColors.accent),
              const SizedBox(height: 4),
              Text('${alert.acknowledgedBy ?? 'Someone'} · ${DateFormat('d MMM, h:mm a').format(alert.acknowledgedAt!)}', style: TextStyle(color: c.textMuted, fontSize: 11)),
            ])
          else
            OutlinedButton(onPressed: onAcknowledge, child: const Text('Mark as seen')),
        ],
    );
  }
}

final _openAlertsProvider = FutureProvider.autoDispose<AlertSummary>((ref) => ref.watch(alertsApiProvider).summary());

/// Dashboard card: how many alerts are still open, by type.
class OpenAlertsCard extends ConsumerWidget {
  const OpenAlertsCard({super.key, required this.onOpen});

  final VoidCallback onOpen;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final data = ref.watch(_openAlertsProvider);
    return SectionCard(
      title: 'Open alerts',
      trailing: TextButton(onPressed: onOpen, child: const Text('All alerts')),
      child: data.when(
        loading: () => const LinearProgressIndicator(),
        error: (e, _) => Text(friendlyError(e)),
        data: (s) {
          if (s.open == 0) return Text('Nothing needs attention.', style: TextStyle(color: context.colors.textSecondary));
          return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              Text('${s.open}', style: const TextStyle(fontSize: 32, fontWeight: FontWeight.w700)),
              const SizedBox(width: 12),
              if (s.criticalOpen > 0) AppBadge('${s.criticalOpen} critical', color: AppColors.danger),
            ]),
            const SizedBox(height: 10),
            Wrap(spacing: 8, runSpacing: 8, children: [
              for (final e in s.byKind.entries) AppBadge('${alertKinds[e.key] ?? e.key} ${e.value}', color: context.colors.textMuted, dot: false),
            ]),
          ]);
        },
      ),
    );
  }
}

/// ALRT-08: Web Push. When the server has push switched on and this browser supports it, one switch turns alerts on for this
/// device, also when DEMPO is closed (iPhone and iPad: after Add to Home Screen). Otherwise the older open-tab pop-up card shows.
class _PushCard extends ConsumerStatefulWidget {
  const _PushCard({required this.fallback});

  final Widget fallback;

  @override
  ConsumerState<_PushCard> createState() => _PushCardState();
}

class _PushCardState extends ConsumerState<_PushCard> {
  String? _key; // null: the server has push off
  bool _loaded = false;
  bool _on = false;
  bool _busy = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _init();
  }

  Future<void> _init() async {
    String? key;
    var on = false;
    try {
      key = await ref.read(alertsApiProvider).pushKey();
      on = key != null && pushSupported() && (await currentPushEndpoint()).isNotEmpty;
    } catch (_) {
      key = null;
    }
    if (mounted) {
      setState(() {
        _key = key;
        _on = on;
        _loaded = true;
      });
    }
  }

  Future<void> _toggle() async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final api = ref.read(alertsApiProvider);
      if (_on) {
        final r = jsonDecode(await unsubscribePush()) as Map<String, dynamic>;
        final endpoint = r['endpoint'] as String? ?? '';
        if (endpoint.isNotEmpty) await api.pushUnsubscribe(endpoint);
        _on = false;
      } else {
        final r = jsonDecode(await subscribePush(_key!)) as Map<String, dynamic>;
        if (r['ok'] != true) throw r['error'] ?? 'Push could not be turned on.';
        await api.pushSubscribe({'endpoint': r['endpoint'], 'p256dh': r['p256dh'], 'auth': r['auth'], 'user_agent': 'web'});
        _on = true;
      }
    } catch (e) {
      _error = e is String ? e : friendlyError(e);
    }
    if (mounted) setState(() => _busy = false);
  }

  @override
  Widget build(BuildContext context) {
    if (!_loaded) return const SizedBox.shrink();
    if (_key == null || !pushSupported()) return widget.fallback;
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: SectionCard(
        title: 'Push notifications',
        subtitle: _on
            ? 'On for this device. New alerts arrive as a pop-up, also when DEMPO is closed.'
            : 'Get new alerts as a pop-up on this device, also when DEMPO is closed.',
        child: Row(children: [
          FilledButton.icon(
            icon: Icon(_on ? Icons.notifications_off_outlined : Icons.notifications_active_outlined),
            label: Text(_on ? 'Turn off' : 'Turn on'),
            onPressed: _busy ? null : _toggle,
          ),
          if (_error != null) Expanded(child: Padding(padding: const EdgeInsets.only(left: 12), child: Text(_error!, style: const TextStyle(color: AppColors.danger, fontSize: 12)))),
        ]),
      ),
    );
  }
}
