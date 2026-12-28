import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/models.dart';
import '../../core/permissions.dart';
import '../../core/theme.dart';
import '../../shared/save_file_stub.dart' if (dart.library.js_interop) '../../shared/save_file.dart';
import '../../shared/widgets.dart';
import '../auth/auth_controller.dart';
import '../branches/branches_api.dart';
import 'reports_api.dart';

final _branchesProvider = FutureProvider.autoDispose<List<Branch>>((ref) => ref.watch(branchesApiProvider).list());

/// Part 4.3: the reports hub (REPT-01 to REPT-05). Each report has filters and exports to PDF, Excel and CSV.
class ReportsScreen extends ConsumerStatefulWidget {
  const ReportsScreen({super.key});

  @override
  ConsumerState<ReportsScreen> createState() => _ReportsScreenState();
}

class _ReportsScreenState extends ConsumerState<ReportsScreen> {
  static const _shownRows = 200;
  String _key = 'performance';
  late DateTimeRange _range = DateTimeRange(start: DateTime.now().subtract(const Duration(days: 29)), end: DateTime.now());
  String? _branchId;
  String? _exporting;
  late Future<ReportData> _future = _load();

  ReportFilter get _filter => ReportFilter(range: _range, branchId: _branchId);

  Future<ReportData> _load() => ref.read(reportsApiProvider).load(_key, _filter);

  void _reload() {
    setState(() {
      _future = _load();
    });
  }

  Future<void> _pickRange() async {
    final picked = await showDateRangePicker(context: context, firstDate: DateTime(2025), lastDate: DateTime.now(), initialDateRange: _range);
    if (picked == null) return;
    if (picked.duration.inDays > 92) {
      if (mounted) showMessage(context, 'Choose a range of at most 3 months.', error: true);
      return;
    }
    _range = picked;
    _reload();
  }

  Future<void> _weekly() async {
    try {
      final result = await ref.read(reportsApiProvider).sendWeekly();
      if (!mounted) return;
      final sent = result['sent'] == true;
      await showDialog<void>(
        context: context,
        builder: (ctx) => AlertDialog(
          title: Text(sent ? 'Sent to ${result['to']}' : 'E-mail is not set up yet'),
          content: SizedBox(
            width: 460,
            child: SingleChildScrollView(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, mainAxisSize: MainAxisSize.min, children: [
                if (!sent) const Padding(padding: EdgeInsets.only(bottom: 12), child: Text('Nothing was sent. This is what the e-mail will say:')),
                SelectableText('${result['text']}'),
              ]),
            ),
          ),
          actions: [FilledButton(onPressed: () => Navigator.pop(ctx), child: const Text('Close'))],
        ),
      );
    } catch (e) {
      if (mounted) showMessage(context, friendlyError(e), error: true);
    }
  }

  Future<void> _export(String format) async {
    setState(() => _exporting = format);
    try {
      final bytes = await ref.read(reportsApiProvider).export(_key, _filter, format);
      final ext = format;
      final mime = switch (format) {
        'pdf' => 'application/pdf',
        'xlsx' => 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        _ => 'text/csv',
      };
      saveFile('dempo-${_key.replaceAll('_', '-')}-${DateFormat('yyyy-MM-dd').format(DateTime.now())}.$ext', bytes, mime: mime);
    } catch (e) {
      if (mounted) showMessage(context, friendlyError(e), error: true);
    } finally {
      if (mounted) setState(() => _exporting = null);
    }
  }

  @override
  Widget build(BuildContext context) {
    final me = ref.watch(currentUserProvider);
    final colors = context.colors;
    final branches = me.can(Perm.reportsView) ? (ref.watch(_branchesProvider).value ?? const <Branch>[]) : const <Branch>[];
    final fmt = DateFormat('d MMM yyyy');
    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        PageHeader(
          title: 'Reports',
          subtitle: 'Performance, employees, attendance, tasks and posture, as PDF, Excel or CSV',
          actions: [
            if (me.can(Perm.reportsView))
              OutlinedButton.icon(onPressed: _weekly, icon: const Icon(Icons.mail_outline, size: 18), label: const Text('E-mail me the weekly summary')),
          ],
        ),
        const SizedBox(height: 12),
        Wrap(spacing: 8, runSpacing: 8, children: [
          for (final e in reportKinds.entries)
            ChoiceChip(
              label: Text(e.value),
              selected: _key == e.key,
              onSelected: (_) {
                _key = e.key;
                _reload();
              },
            ),
        ]),
        const SizedBox(height: 6),
        Text(reportBlurbs[_key]!, style: TextStyle(color: colors.textMuted, fontSize: 12)),
        const SizedBox(height: 12),
        Wrap(spacing: 10, runSpacing: 10, crossAxisAlignment: WrapCrossAlignment.center, children: [
          OutlinedButton.icon(
            style: kFilterButton,
            icon: const Icon(Icons.date_range_outlined, size: 16),
            label: Text('${fmt.format(_range.start)} – ${fmt.format(_range.end)}'),
            onPressed: _pickRange,
          ),
          if (branches.length > 1)
            SizedBox(
              width: 200,
              child: DropdownButtonFormField<String?>(
                initialValue: _branchId,
                isExpanded: true,
                decoration: const InputDecoration(labelText: 'Branch', isDense: true),
                items: [
                  const DropdownMenuItem<String?>(value: null, child: Text('All branches')),
                  for (final b in branches) DropdownMenuItem<String?>(value: b.id, child: Text(b.name)),
                ],
                onChanged: (v) {
                  _branchId = v;
                  _reload();
                },
              ),
            ),
        ]),
        const SizedBox(height: 16),
        FutureBuilder<ReportData>(
          future: _future,
          builder: (context, snap) {
            if (snap.hasError) return ErrorView(message: friendlyError(snap.error!), onRetry: _reload);
            if (!snap.hasData) return const Padding(padding: EdgeInsets.all(40), child: Center(child: CircularProgressIndicator()));
            final r = snap.data!;
            final shown = r.rows.take(_shownRows).toList();
            return SectionCard(
              title: r.title,
              subtitle: r.subtitle,
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                if (r.summary.isNotEmpty) Padding(padding: const EdgeInsets.only(bottom: 12), child: Text(r.summary)),
                if (r.rows.isEmpty)
                  const EmptyView(message: 'No data for these filters.', icon: Icons.table_rows_outlined)
                else
                  LayoutBuilder(
                    builder: (context, box) => Container(
                      decoration: BoxDecoration(border: Border.all(color: colors.border), borderRadius: BorderRadius.circular(AppRadius.lg)),
                      child: SingleChildScrollView(
                        scrollDirection: Axis.horizontal,
                        child: ConstrainedBox(
                          constraints: BoxConstraints(minWidth: box.maxWidth - 2),
                          child: DataTable(
                            columnSpacing: 22,
                            headingRowHeight: 48,
                            dataRowMinHeight: 44,
                            dataRowMaxHeight: 52,
                            columns: [for (final c in r.columns) DataColumn(label: Text(c, style: TextStyle(color: colors.textSecondary, fontSize: 13)))],
                            rows: [
                              for (final row in shown)
                                DataRow(cells: [
                                  for (final c in row) DataCell(Text(c, style: TextStyle(fontSize: 13, color: c.toLowerCase() == 'active' ? AppColors.accent : null))),
                                ]),
                            ],
                          ),
                        ),
                      ),
                    ),
                  ),
                if (r.rows.length > _shownRows)
                  Padding(
                    padding: const EdgeInsets.only(top: 10),
                    child: Text('Showing the first $_shownRows of ${r.rows.length} rows. The exported file has all of them.', style: TextStyle(color: colors.textMuted, fontSize: 12)),
                  ),
              ]),
            );
          },
        ),
        const SizedBox(height: 16),
        Wrap(alignment: WrapAlignment.end, spacing: 14, runSpacing: 10, children: [
          for (final f in const [('pdf', 'Export PDF', Icons.picture_as_pdf_outlined), ('xlsx', 'Export Excel', Icons.table_chart_outlined), ('csv', 'Export CSV', Icons.description_outlined)])
            FilledButton.icon(
              style: FilledButton.styleFrom(minimumSize: const Size(180, 52)),
              icon: _exporting == f.$1 ? const SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2)) : Icon(f.$3, size: 18),
              label: Text(f.$2),
              onPressed: _exporting == null ? () => _export(f.$1) : null,
            ),
        ]),
      ],
    );
  }
}
