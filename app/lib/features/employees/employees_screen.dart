import 'dart:async';

import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';

import '../../core/api_client.dart';
import '../../core/models.dart';
import '../../core/providers.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import '../auth/auth_controller.dart';
import '../branches/branches_api.dart';
import 'employees_api.dart';

final employeesApiProvider = Provider<EmployeesApi>((ref) => EmployeesApi(ref.watch(apiClientProvider)));

final _dateFormat = DateFormat('d MMM y');

/// Employee list with search, filters and pagination 10/25/50 (EMPL-01).
/// Add/edit forms and the profile tabs follow in Phase 2 (EMPL-02, EMPL-03).
class EmployeesScreen extends ConsumerStatefulWidget {
  const EmployeesScreen({super.key, this.initialSearch});

  /// Pre-filled search, e.g. from the Ctrl+K command palette (/employees?q=...).
  final String? initialSearch;

  @override
  ConsumerState<EmployeesScreen> createState() => _EmployeesScreenState();
}

class _EmployeesScreenState extends ConsumerState<EmployeesScreen> {
  final _search = TextEditingController();
  Timer? _debounce;

  String? _branchId;
  String? _departmentId;
  String? _status;
  int _page = 1;
  int _pageSize = 10;

  List<Branch> _branches = [];
  List<Department> _departments = [];
  PageResult<Employee>? _result;
  String? _error;
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _search.text = widget.initialSearch ?? '';
    _loadFilters();
    _load();
  }

  @override
  void didUpdateWidget(EmployeesScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.initialSearch != oldWidget.initialSearch) {
      _search.text = widget.initialSearch ?? '';
      _page = 1;
      _load();
    }
  }

  @override
  void dispose() {
    _debounce?.cancel();
    _search.dispose();
    super.dispose();
  }

  Future<void> _loadFilters() async {
    try {
      final api = ref.read(branchesApiProvider);
      final results = await Future.wait([api.list(), api.departments()]);
      if (!mounted) return;
      setState(() {
        _branches = results[0] as List<Branch>;
        _departments = results[1] as List<Department>;
      });
    } catch (_) {
      // Filters are optional; the list still works without them.
    }
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final result = await ref.read(employeesApiProvider).list(
            EmployeeQuery(
              search: _search.text.trim(),
              branchId: _branchId,
              departmentId: _departmentId,
              status: _status,
              page: _page,
              pageSize: _pageSize,
            ),
          );
      if (mounted) setState(() => _result = result);
    } catch (error) {
      if (mounted) setState(() => _error = friendlyError(error));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  void _resetAndLoad() {
    _page = 1;
    _load();
  }

  void _onSearchChanged(String _) {
    _debounce?.cancel();
    _debounce = Timer(const Duration(milliseconds: 350), _resetAndLoad);
  }

  void _openDetail(Employee employee) {
    showDialog<void>(context: context, builder: (_) => _EmployeeDetailDialog(employeeId: employee.id));
  }

  @override
  Widget build(BuildContext context) {
    final me = ref.watch(currentUserProvider);
    final departments = _branchId == null ? _departments : _departments.where((d) => d.branchId == _branchId).toList();
    final total = _result?.total;

    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        PageHeader(
          title: 'Employees',
          subtitle: total == null
              ? 'Loading…'
              : '$total ${total == 1 ? 'employee' : 'employees'}${me.role.scope == 'branch' ? ' in ${me.branch?.name}' : ''}',
        ),
        const SizedBox(height: 20),
        Wrap(
          spacing: 12,
          runSpacing: 12,
          children: [
            SizedBox(
              width: 300,
              child: TextField(
                controller: _search,
                onChanged: _onSearchChanged,
                decoration: const InputDecoration(hintText: 'Search name, ID or email', prefixIcon: Icon(Icons.search)),
              ),
            ),
            if (me.role.scope == 'all')
              _Filter(
                label: 'Branch',
                value: _branchId,
                options: {for (final b in _branches) b.id: b.name},
                onChanged: (value) {
                  _branchId = value;
                  _departmentId = null;
                  _resetAndLoad();
                },
              ),
            _Filter(
              label: 'Department',
              value: _departmentId,
              options: {
                for (final d in departments)
                  d.id: _branchId == null && me.role.scope == 'all' ? '${d.name} · ${_branchName(d.branchId)}' : d.name,
              },
              onChanged: (value) {
                _departmentId = value;
                _resetAndLoad();
              },
            ),
            _Filter(
              label: 'Status',
              value: _status,
              options: const {'active': 'Active', 'on_leave': 'On leave', 'inactive': 'Inactive'},
              onChanged: (value) {
                _status = value;
                _resetAndLoad();
              },
            ),
          ],
        ),
        const SizedBox(height: 20),
        Card(
          clipBehavior: Clip.antiAlias,
          child: Column(
            children: [
              if (_loading) const LinearProgressIndicator(minHeight: 2),
              if (_error != null)
                ErrorView(message: _error!, onRetry: _load)
              else if (_result == null)
                const Padding(padding: EdgeInsets.all(16), child: SkeletonList())
              else if (_result!.items.isEmpty)
                const EmptyView(message: 'No employees match these filters.', icon: Icons.person_search_outlined)
              else
                LayoutBuilder(
                  builder: (context, constraints) => constraints.maxWidth >= 900
                      ? _EmployeeTable(employees: _result!.items, onOpen: _openDetail)
                      : _EmployeeList(employees: _result!.items, onOpen: _openDetail),
                ),
              if (_result != null && _result!.total > 0) ...[
                const Divider(),
                _Pagination(
                  result: _result!,
                  pageSize: _pageSize,
                  onPageSize: (size) {
                    _pageSize = size;
                    _resetAndLoad();
                  },
                  onPage: (page) {
                    _page = page;
                    _load();
                  },
                ),
              ],
            ],
          ),
        ),
      ],
    );
  }

  String _branchName(String id) => _branches.where((b) => b.id == id).map((b) => b.code).firstOrNull ?? '';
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
      width: 210,
      child: DropdownButtonFormField<String?>(
        key: ValueKey('$label-$value-${options.length}'),
        initialValue: options.containsKey(value) ? value : null,
        isExpanded: true,
        decoration: InputDecoration(labelText: label),
        items: [
          const DropdownMenuItem<String?>(value: null, child: Text('All')),
          for (final entry in options.entries)
            DropdownMenuItem<String?>(value: entry.key, child: Text(entry.value, overflow: TextOverflow.ellipsis)),
        ],
        onChanged: onChanged,
      ),
    );
  }
}

class _EmployeeTable extends StatelessWidget {
  const _EmployeeTable({required this.employees, required this.onOpen});

  final List<Employee> employees;
  final ValueChanged<Employee> onOpen;

  @override
  Widget build(BuildContext context) {
    final header = TextStyle(color: context.colors.textSecondary, fontWeight: FontWeight.w600, fontSize: 12);
    return SizedBox(
      width: double.infinity,
      child: DataTable(
        showCheckboxColumn: false,
        headingRowColor: WidgetStateProperty.all(context.colors.surfaceHigh),
        dataRowMinHeight: 60,
        dataRowMaxHeight: 64,
        columnSpacing: 20,
        columns: [
          DataColumn(label: Text('EMPLOYEE', style: header)),
          DataColumn(label: Text('ID', style: header)),
          DataColumn(label: Text('BRANCH', style: header)),
          DataColumn(label: Text('DEPARTMENT', style: header)),
          DataColumn(label: Text('POSITION', style: header)),
          DataColumn(label: Text('JOINED', style: header)),
          DataColumn(label: Text('STATUS', style: header)),
        ],
        rows: [
          for (final e in employees)
            DataRow(
              onSelectChanged: (_) => onOpen(e),
              cells: [
                DataCell(
                  Row(
                    children: [
                      AppAvatar(name: e.fullName, url: e.photoUrl, size: 36),
                      const SizedBox(width: 12),
                      Column(
                        mainAxisAlignment: MainAxisAlignment.center,
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(e.fullName, style: const TextStyle(fontWeight: FontWeight.w600)),
                          Text(e.email, style: TextStyle(color: context.colors.textSecondary, fontSize: 12)),
                        ],
                      ),
                    ],
                  ),
                ),
                DataCell(Text(e.code)),
                DataCell(Text(e.branch.name)),
                DataCell(Text(e.department?.name ?? '—')),
                DataCell(Text(e.position ?? '—')),
                DataCell(Text(e.joiningDate == null ? '—' : _dateFormat.format(e.joiningDate!))),
                DataCell(StatusChip(e.status)),
              ],
            ),
        ],
      ),
    );
  }
}

class _EmployeeList extends StatelessWidget {
  const _EmployeeList({required this.employees, required this.onOpen});

  final List<Employee> employees;
  final ValueChanged<Employee> onOpen;

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        for (final e in employees) ...[
          ListTile(
            onTap: () => onOpen(e),
            leading: AppAvatar(name: e.fullName, url: e.photoUrl, size: 40),
            title: Text(e.fullName, style: const TextStyle(fontWeight: FontWeight.w600)),
            subtitle: Text(
              '${e.code} · ${e.position ?? 'No position'}\n${e.branch.name}${e.department != null ? ' · ${e.department!.name}' : ''}',
              style: TextStyle(color: context.colors.textSecondary),
            ),
            isThreeLine: true,
            trailing: StatusChip(e.status),
          ),
          if (e != employees.last) const Divider(indent: 72),
        ],
      ],
    );
  }
}

class _Pagination extends StatelessWidget {
  const _Pagination({required this.result, required this.pageSize, required this.onPageSize, required this.onPage});

  final PageResult<Employee> result;
  final int pageSize;
  final ValueChanged<int> onPageSize;
  final ValueChanged<int> onPage;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
      child: Wrap(
        alignment: WrapAlignment.end,
        crossAxisAlignment: WrapCrossAlignment.center,
        spacing: 16,
        children: [
          Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text('Rows per page', style: TextStyle(color: context.colors.textSecondary)),
              const SizedBox(width: 8),
              DropdownButton<int>(
                value: pageSize,
                underline: const SizedBox.shrink(),
                items: const [10, 25, 50].map((s) => DropdownMenuItem(value: s, child: Text('$s'))).toList(),
                onChanged: (s) => s == null ? null : onPageSize(s),
              ),
            ],
          ),
          Text('${result.firstIndex}–${result.lastIndex} of ${result.total}', style: TextStyle(color: context.colors.textSecondary)),
          Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              IconButton(
                tooltip: 'Previous page',
                onPressed: result.hasPrevious ? () => onPage(result.page - 1) : null,
                icon: const Icon(Icons.chevron_left),
              ),
              IconButton(
                tooltip: 'Next page',
                onPressed: result.hasNext ? () => onPage(result.page + 1) : null,
                icon: const Icon(Icons.chevron_right),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

class _EmployeeDetailDialog extends ConsumerWidget {
  const _EmployeeDetailDialog({required this.employeeId});

  final String employeeId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return AlertDialog(
      content: SizedBox(
        width: 520,
        child: FutureBuilder<Employee>(
          future: ref.read(employeesApiProvider).get(employeeId),
          builder: (context, snapshot) {
            if (snapshot.hasError) return ErrorView(message: friendlyError(snapshot.error!));
            if (!snapshot.hasData) {
              return const SizedBox(height: 200, child: Center(child: CircularProgressIndicator()));
            }
            final e = snapshot.data!;
            String? date(DateTime? d) => d == null ? null : _dateFormat.format(d);
            return SingleChildScrollView(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      AppAvatar(name: e.fullName, url: e.photoUrl, size: 64),
                      const SizedBox(width: 16),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(e.fullName, style: Theme.of(context).textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w700)),
                            Text('${e.code} · ${e.position ?? '—'}', style: TextStyle(color: context.colors.textSecondary)),
                            const SizedBox(height: 6),
                            StatusChip(e.status),
                          ],
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 20),
                  InfoRow(label: 'Email', value: e.email, icon: Icons.mail_outline),
                  InfoRow(label: 'Phone', value: e.phone, icon: Icons.phone_outlined),
                  InfoRow(label: 'Branch', value: e.branch.name, icon: Icons.apartment_outlined),
                  InfoRow(label: 'Department', value: e.department?.name, icon: Icons.workspaces_outline),
                  InfoRow(label: 'Joined', value: date(e.joiningDate), icon: Icons.event_outlined),
                  InfoRow(label: 'Gender', value: _capitalise(e.gender), icon: Icons.wc_outlined),
                  InfoRow(label: 'Date of birth', value: date(e.dateOfBirth), icon: Icons.cake_outlined),
                  InfoRow(label: 'CNIC', value: e.cnic, icon: Icons.badge_outlined),
                  InfoRow(label: 'Address', value: e.address, icon: Icons.place_outlined),
                ],
              ),
            );
          },
        ),
      ),
      actions: [TextButton(onPressed: () => Navigator.pop(context), child: const Text('Close'))],
    );
  }

  static String? _capitalise(String? s) => s == null || s.isEmpty ? s : s[0].toUpperCase() + s.substring(1);
}
