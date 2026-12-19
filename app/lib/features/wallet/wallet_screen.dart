import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/providers.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';

final _money = NumberFormat('#,##,##0.##'); // Pakistani style: 1,50,000 (lakh), not 150,000

String rupees(Object? v) => v == null ? '-' : 'Rs. ${_money.format(num.parse('$v'))}';

/// "My Wallet": my salary, my days and my tasks for a month. The take-home is an estimate, not a payslip.
class WalletScreen extends ConsumerStatefulWidget {
  const WalletScreen({super.key});

  @override
  ConsumerState<WalletScreen> createState() => _WalletScreenState();
}

class _WalletScreenState extends ConsumerState<WalletScreen> {
  late DateTime _month = DateTime(DateTime.now().year, DateTime.now().month);
  Map<String, dynamic>? _data;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _error = null;
      _data = null;
    });
    try {
      final d = await ref.read(apiClientProvider).get('/wallet', query: {'month': DateFormat('yyyy-MM').format(_month)}) as Map<String, dynamic>;
      if (mounted) setState(() => _data = d);
    } catch (e) {
      if (mounted) setState(() => _error = friendlyError(e));
    }
  }

  void _shift(int by) {
    setState(() => _month = DateTime(_month.year, _month.month + by));
    _load();
  }

  @override
  Widget build(BuildContext context) {
    final d = _data;
    final c = context.colors;
    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        const PageHeader(title: 'My Wallet', subtitle: 'Your salary, your days and your tasks for the month'),
        const SizedBox(height: 12),
        Row(children: [
          IconButton(tooltip: 'Earlier month', onPressed: () => _shift(-1), icon: const Icon(Icons.chevron_left)),
          Text(DateFormat('MMMM yyyy').format(_month), style: context.text.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
          IconButton(tooltip: 'Later month', onPressed: () => _shift(1), icon: const Icon(Icons.chevron_right)),
          TextButton(onPressed: () => setState(() { _month = DateTime(DateTime.now().year, DateTime.now().month); _load(); }), child: const Text('This month')),
        ]),
        const SizedBox(height: 12),
        if (_error != null) ErrorView(message: _error!, onRetry: _load) else if (d == null) const SizedBox(height: 300, child: Center(child: CircularProgressIndicator())) else ..._body(d, c),
      ],
    );
  }

  List<Widget> _body(Map<String, dynamic> d, AppPalette c) {
    final t = d['tasks'] as Map<String, dynamic>;
    final hasSalary = d['monthly_salary'] != null;
    Widget grid(List<Widget> cards) => LayoutBuilder(builder: (_, box) {
          final cols = box.maxWidth > 900 ? 4 : (box.maxWidth > 560 ? 2 : 1);
          final w = (box.maxWidth - (cols - 1) * 12) / cols;
          return Wrap(spacing: 12, runSpacing: 12, children: [for (final x in cards) SizedBox(width: w, child: x)]);
        });
    return [
      grid([
        StatCard(label: 'Monthly salary', value: rupees(d['monthly_salary']), icon: Icons.account_balance_wallet_outlined, color: AppColors.purple, caption: hasSalary ? null : 'Not set yet. Ask HR.'),
        StatCard(label: 'Estimated take-home', value: rupees(d['estimated_take_home']), icon: Icons.savings_outlined, color: AppColors.accent, caption: (d['month_finished'] as bool) ? 'Month finished' : 'If nothing changes'),
        StatCard(label: 'Deduction for absences', value: rupees(d['deduction']), icon: Icons.remove_circle_outline, color: AppColors.danger, caption: hasSalary ? 'One day pay: ${rupees(d['pay_per_day'])}' : null),
        StatCard(label: 'Working days in month', value: '${d['working_days']}', icon: Icons.calendar_month_outlined, color: AppColors.primary),
        StatCard(label: 'Days present', value: '${d['days_present']}', icon: Icons.check_circle_outline, color: AppColors.accent),
        StatCard(label: 'Absent days', value: '${d['absent_days']}', icon: Icons.person_off_outlined, color: AppColors.danger),
        StatCard(label: 'Late days', value: '${d['late_days']}', icon: Icons.schedule, color: AppColors.warning),
        StatCard(label: 'Leave days', value: '${d['leave_days']}', icon: Icons.beach_access_outlined, color: AppColors.info),
      ]),
      const SizedBox(height: 20),
      SectionCard(
        title: 'My tasks this month',
        subtitle: 'Tasks due in ${DateFormat('MMMM').format(_month)}',
        child: grid([
          StatCard(label: 'To do', value: '${t['todo']}', icon: Icons.radio_button_unchecked, color: AppColors.info),
          StatCard(label: 'In progress', value: '${t['in_progress']}', icon: Icons.autorenew, color: AppColors.primary),
          StatCard(label: 'In review', value: '${t['review']}', icon: Icons.rate_review_outlined, color: AppColors.warning),
          StatCard(label: 'Done', value: '${t['done']}', icon: Icons.task_alt, color: AppColors.accent, caption: t['overdue'] == 0 ? null : '${t['overdue']} overdue'),
        ]),
      ),
      const SizedBox(height: 16),
      Text(d['note'] as String, style: TextStyle(color: c.textMuted, fontSize: 12)),
    ];
  }
}
