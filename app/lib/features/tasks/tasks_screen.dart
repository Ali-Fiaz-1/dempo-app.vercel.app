import 'dart:async';

import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';

import '../../core/api_client.dart';
import '../../core/models.dart';
import '../../core/permissions.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import '../auth/auth_controller.dart';
import '../employees/employees_api.dart';
import 'task_month_strip.dart';
import 'tasks_api.dart';

Color _priorityColor(String p) => switch (p) {
      'high' => AppColors.danger,
      'medium' => AppColors.warning,
      _ => const Color(0xFF8A97AB),
    };

Color _columnColor(String s) => switch (s) {
      'in_progress' => AppColors.primary,
      'review' => AppColors.purple,
      'done' => AppColors.accent,
      _ => const Color(0xFF8A97AB),
    };

final _due = DateFormat('d MMM, h:mm a');

/// Task board (TASK-01 to TASK-05): four columns, move with the buttons the server allows.
class TasksScreen extends ConsumerStatefulWidget {
  const TasksScreen({super.key});

  @override
  ConsumerState<TasksScreen> createState() => _TasksScreenState();
}

class _TasksScreenState extends ConsumerState<TasksScreen> {
  List<Task>? _tasks;
  String? _error;
  bool _mine = false;
  String? _priority;
  String _search = '';
  Timer? _debounce;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _debounce?.cancel();
    super.dispose();
  }

  Future<void> _load() async {
    try {
      final t = await ref.read(tasksApiProvider).list(mine: _mine, search: _search, priority: _priority);
      if (!mounted) return;
      setState(() {
        _tasks = t;
        _error = null;
      });
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    }
  }

  Future<void> _create() async {
    final saved = await showDialog<bool>(context: context, builder: (_) => const _TaskFormDialog());
    if (saved == true) _load();
  }

  Future<void> _open(Task t) async {
    final changed = await showDialog<bool>(context: context, builder: (_) => _TaskDialog(taskId: t.id));
    if (changed == true) _load();
  }

  Future<void> _move(Task t, String to) async {
    try {
      await ref.read(tasksApiProvider).move(t.id, to);
      _load();
    } on ApiException catch (e) {
      if (mounted) AppToast.show(context, e.message, kind: ToastKind.error);
    }
  }

  @override
  Widget build(BuildContext context) {
    final me = ref.watch(currentUserProvider);
    final canCreate = me.can(Perm.tasksManage);
    final tasks = _tasks;
    return Padding(
      padding: const EdgeInsets.all(24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          PageHeader(
            title: 'Tasks',
            subtitle: tasks == null ? 'Loading…' : '${tasks.where((t) => t.status != 'done').length} open · ${tasks.where((t) => t.overdue).length} overdue',
            actions: [if (canCreate) FilledButton.icon(onPressed: _create, icon: const Icon(Icons.add, size: 18), label: const Text('New task'))],
          ),
          const SizedBox(height: 8),
          const TaskMonthStrip(),
          const SizedBox(height: 14),
          Wrap(
            spacing: 12,
            runSpacing: 10,
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              SizedBox(
                width: 260,
                child: TextField(
                  decoration: const InputDecoration(hintText: 'Search tasks', prefixIcon: Icon(Icons.search), isDense: true),
                  onChanged: (v) {
                    _debounce?.cancel();
                    _debounce = Timer(const Duration(milliseconds: 300), () {
                      _search = v.trim();
                      _load();
                    });
                  },
                ),
              ),
              if (canCreate)
                FilterChip(
                  label: const Text('Only mine'),
                  selected: _mine,
                  onSelected: (v) {
                    setState(() => _mine = v);
                    _load();
                  },
                ),
              for (final p in const ['high', 'medium', 'low'])
                ChoiceChip(
                  label: Text(p[0].toUpperCase() + p.substring(1)),
                  selected: _priority == p,
                  onSelected: (v) {
                    setState(() => _priority = v ? p : null);
                    _load();
                  },
                ),
            ],
          ),
          const SizedBox(height: 14),
          Expanded(
            child: _error != null
                ? ErrorView(message: _error!, onRetry: _load)
                : tasks == null
                    ? const SkeletonList()
                    : tasks.isEmpty
                        ? EmptyState(
                            icon: Icons.view_kanban_outlined,
                            title: 'No tasks yet',
                            message: canCreate ? 'Create the first task and assign it to someone.' : 'Tasks assigned to you will appear here.',
                          )
                        : LayoutBuilder(
                            builder: (_, box) {
                              final wide = box.maxWidth >= 980;
                              final cols = [
                                for (final s in taskColumns) _Column(status: s, tasks: tasks.where((t) => t.status == s).toList(), onOpen: _open, onMove: _move),
                              ];
                              if (wide) {
                                return Row(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [for (final c in cols) Expanded(child: Padding(padding: const EdgeInsets.only(right: 12), child: c))],
                                );
                              }
                              return ListView(children: [for (final c in cols) Padding(padding: const EdgeInsets.only(bottom: 16), child: c)]);
                            },
                          ),
          ),
        ],
      ),
    );
  }
}

class _Column extends StatelessWidget {
  const _Column({required this.status, required this.tasks, required this.onOpen, required this.onMove});

  final String status;
  final List<Task> tasks;
  final void Function(Task) onOpen;
  final void Function(Task, String) onMove;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Container(
      padding: const EdgeInsets.all(10),
      decoration: BoxDecoration(color: c.surface, borderRadius: BorderRadius.circular(AppRadius.lg), border: Border.all(color: c.border)),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        mainAxisSize: MainAxisSize.min,
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(6, 4, 6, 10),
            child: Row(
              children: [
                Container(width: 8, height: 8, decoration: BoxDecoration(color: _columnColor(status), shape: BoxShape.circle)),
                const SizedBox(width: 8),
                Text(taskStatusLabel(status), style: const TextStyle(fontWeight: FontWeight.w700)),
                const Spacer(),
                Text('${tasks.length}', style: TextStyle(color: c.textMuted, fontFeatures: tabularFigures)),
              ],
            ),
          ),
          if (tasks.isEmpty) Padding(padding: const EdgeInsets.all(14), child: Text('Nothing here', textAlign: TextAlign.center, style: TextStyle(color: c.textMuted))),
          for (final t in tasks)
            Padding(
              padding: const EdgeInsets.only(bottom: 8),
              child: _TaskCard(task: t, onOpen: () => onOpen(t), onMove: (to) => onMove(t, to)),
            ),
        ],
      ),
    );
  }
}

class _TaskCard extends StatelessWidget {
  const _TaskCard({required this.task, required this.onOpen, required this.onMove});

  final Task task;
  final VoidCallback onOpen;
  final void Function(String) onMove;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final t = task;
    return HoverCard(
      onTap: onOpen,
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Container(width: 4, height: 16, decoration: BoxDecoration(color: _priorityColor(t.priority), borderRadius: BorderRadius.circular(2))),
                const SizedBox(width: 8),
                Expanded(child: Text(t.title, maxLines: 2, overflow: TextOverflow.ellipsis, style: const TextStyle(fontWeight: FontWeight.w600))),
              ],
            ),
            const SizedBox(height: 8),
            Row(
              children: [
                AppAvatar(name: t.assigneeName, size: 22),
                const SizedBox(width: 6),
                Expanded(child: Text(t.assigneeName, overflow: TextOverflow.ellipsis, style: TextStyle(color: c.textSecondary, fontSize: 12))),
                if (t.commentCount > 0) ...[Icon(Icons.chat_bubble_outline, size: 14, color: c.textMuted), const SizedBox(width: 3), Text('${t.commentCount}', style: TextStyle(color: c.textMuted, fontSize: 12))],
              ],
            ),
            const SizedBox(height: 8),
            Row(
              children: [
                Icon(Icons.schedule, size: 14, color: t.overdue ? AppColors.danger : c.textMuted),
                const SizedBox(width: 4),
                Text(_due.format(t.dueAt), style: TextStyle(fontSize: 12, color: t.overdue ? AppColors.danger : c.textMuted)),
                if (t.overdue) ...[const SizedBox(width: 6), const AppBadge('Overdue', color: AppColors.danger, dot: false)],
                if (t.status == 'done' && t.onTime == false) ...[const SizedBox(width: 6), const AppBadge('Late', color: AppColors.warning, dot: false)],
              ],
            ),
            if (t.allowedMoves.isNotEmpty) ...[
              const SizedBox(height: 8),
              Wrap(
                spacing: 6,
                runSpacing: 4,
                children: [
                  for (final to in t.allowedMoves)
                    InkWell(
                      onTap: () => onMove(to),
                      borderRadius: BorderRadius.circular(6),
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                        decoration: BoxDecoration(border: Border.all(color: _columnColor(to).withValues(alpha: 0.6)), borderRadius: BorderRadius.circular(6)),
                        child: Text('→ ${taskStatusLabel(to)}', style: TextStyle(fontSize: 11, color: _columnColor(to))),
                      ),
                    ),
                ],
              ),
            ],
          ],
        ),
      ),
    );
  }
}

class _TaskDialog extends ConsumerStatefulWidget {
  const _TaskDialog({required this.taskId});

  final String taskId;

  @override
  ConsumerState<_TaskDialog> createState() => _TaskDialogState();
}

class _TaskDialogState extends ConsumerState<_TaskDialog> {
  Task? _task;
  String? _error;
  bool _changed = false;
  final _comment = TextEditingController();

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _comment.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    try {
      final t = await ref.read(tasksApiProvider).get(widget.taskId);
      if (mounted) setState(() => _task = t);
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    }
  }

  Future<void> _send() async {
    final text = _comment.text.trim();
    if (text.isEmpty) return;
    try {
      await ref.read(tasksApiProvider).comment(widget.taskId, text);
      _comment.clear();
      _changed = true;
      _load();
    } on ApiException catch (e) {
      if (mounted) AppToast.show(context, e.message, kind: ToastKind.error);
    }
  }

  Future<void> _delete() async {
    try {
      await ref.read(tasksApiProvider).delete(widget.taskId);
      if (mounted) Navigator.of(context).pop(true);
    } on ApiException catch (e) {
      if (mounted) AppToast.show(context, e.message, kind: ToastKind.error);
    }
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final t = _task;
    return AlertDialog(
      title: Text(t?.title ?? 'Task'),
      content: SizedBox(
        width: 520,
        child: _error != null
            ? Text(_error!, style: const TextStyle(color: AppColors.danger))
            : t == null
                ? const SizedBox(height: 160, child: SkeletonList(rows: 3))
                : SingleChildScrollView(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Wrap(
                          spacing: 8,
                          runSpacing: 6,
                          children: [
                            AppBadge(taskStatusLabel(t.status), color: _columnColor(t.status)),
                            AppBadge('${t.priority[0].toUpperCase()}${t.priority.substring(1)} priority', color: _priorityColor(t.priority), dot: false),
                            if (t.overdue) const AppBadge('Overdue', color: AppColors.danger, dot: false),
                          ],
                        ),
                        const SizedBox(height: 12),
                        InfoRow(label: 'Assigned to', value: t.assigneeName, icon: Icons.person_outline),
                        InfoRow(label: 'Due', value: DateFormat('EEE d MMM yyyy, h:mm a').format(t.dueAt), icon: Icons.schedule),
                        InfoRow(label: 'Created by', value: t.createdBy, icon: Icons.edit_note),
                        if (t.description != null) ...[const SizedBox(height: 8), Text(t.description!, style: const TextStyle(height: 1.5))],
                        const Divider(height: 28),
                        Text('Comments', style: context.text.titleSmall?.copyWith(fontWeight: FontWeight.w700)),
                        const SizedBox(height: 8),
                        if (t.comments.isEmpty) Text('No comments yet.', style: TextStyle(color: c.textMuted)),
                        for (final cm in t.comments)
                          Padding(
                            padding: const EdgeInsets.only(bottom: 10),
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text('${cm.author ?? 'Someone'}${cm.createdAt == null ? '' : '  ·  ${DateFormat('d MMM, h:mm a').format(cm.createdAt!.toLocal())}'}', style: TextStyle(color: c.textMuted, fontSize: 12)),
                                Text(cm.body),
                              ],
                            ),
                          ),
                        const SizedBox(height: 6),
                        Row(
                          children: [
                            Expanded(child: TextField(controller: _comment, decoration: const InputDecoration(hintText: 'Write a comment', isDense: true), onSubmitted: (_) => _send())),
                            const SizedBox(width: 8),
                            IconButton.filled(onPressed: _send, icon: const Icon(Icons.send_rounded, size: 18)),
                          ],
                        ),
                      ],
                    ),
                  ),
      ),
      actions: [
        if (t != null && t.canEdit) TextButton(onPressed: _delete, child: const Text('Delete', style: TextStyle(color: AppColors.danger))),
        TextButton(onPressed: () => Navigator.of(context).pop(_changed), child: const Text('Close')),
      ],
    );
  }
}

class _TaskFormDialog extends ConsumerStatefulWidget {
  const _TaskFormDialog();

  @override
  ConsumerState<_TaskFormDialog> createState() => _TaskFormDialogState();
}

class _TaskFormDialogState extends ConsumerState<_TaskFormDialog> {
  final _title = TextEditingController();
  final _desc = TextEditingController();
  List<Employee> _people = const [];
  String? _assignee;
  String _priority = 'medium';
  DateTime _due = DateTime.now().add(const Duration(days: 2)).copyWith(hour: 18, minute: 0, second: 0, millisecond: 0, microsecond: 0);
  bool _saving = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    ref.read(employeesApiProvider).list(const EmployeeQuery(status: 'active', pageSize: 50)).then((r) {
      if (mounted) setState(() => _people = r.items);
    });
  }

  @override
  void dispose() {
    _title.dispose();
    _desc.dispose();
    super.dispose();
  }

  Future<void> _pickDue() async {
    final d = await showDatePicker(context: context, initialDate: _due, firstDate: DateTime.now().subtract(const Duration(days: 1)), lastDate: DateTime.now().add(const Duration(days: 730)));
    if (d == null || !mounted) return;
    final t = await showTimePicker(context: context, initialTime: TimeOfDay.fromDateTime(_due));
    if (t == null) return;
    setState(() => _due = DateTime(d.year, d.month, d.day, t.hour, t.minute));
  }

  Future<void> _save() async {
    if (_title.text.trim().length < 2 || _assignee == null) {
      setState(() => _error = 'Enter a title and choose who it is for.');
      return;
    }
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await ref.read(tasksApiProvider).create(title: _title.text.trim(), description: _desc.text.trim(), assigneeId: _assignee!, dueAt: _due, priority: _priority);
      if (mounted) {
        Navigator.of(context).pop(true);
        AppToast.show(context, 'Task created. The assignee was notified.', kind: ToastKind.success);
      }
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('New task'),
      content: SizedBox(
        width: 460,
        child: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              if (_error != null) Padding(padding: const EdgeInsets.only(bottom: 12), child: Text(_error!, style: const TextStyle(color: AppColors.danger))),
              TextField(controller: _title, autofocus: true, decoration: const InputDecoration(labelText: 'Title')),
              const SizedBox(height: 14),
              TextField(controller: _desc, maxLines: 3, decoration: const InputDecoration(labelText: 'Details (optional)')),
              const SizedBox(height: 14),
              DropdownButtonFormField<String>(
                initialValue: _assignee,
                isExpanded: true,
                decoration: const InputDecoration(labelText: 'Assign to'),
                items: [for (final p in _people) DropdownMenuItem(value: p.id, child: Text('${p.fullName}  ·  ${p.code}', overflow: TextOverflow.ellipsis))],
                onChanged: (v) => setState(() => _assignee = v),
              ),
              const SizedBox(height: 14),
              InkWell(
                onTap: _pickDue,
                child: InputDecorator(
                  decoration: const InputDecoration(labelText: 'Due', suffixIcon: Icon(Icons.event_outlined, size: 18)),
                  child: Text(DateFormat('EEE d MMM yyyy, h:mm a').format(_due)),
                ),
              ),
              const SizedBox(height: 14),
              SegmentedButton<String>(
                segments: const [ButtonSegment(value: 'low', label: Text('Low')), ButtonSegment(value: 'medium', label: Text('Medium')), ButtonSegment(value: 'high', label: Text('High'))],
                selected: {_priority},
                onSelectionChanged: (s) => setState(() => _priority = s.first),
              ),
            ],
          ),
        ),
      ),
      actions: [
        TextButton(onPressed: _saving ? null : () => Navigator.of(context).pop(false), child: const Text('Cancel')),
        FilledButton(onPressed: _saving ? null : _save, child: const Text('Create task')),
      ],
    );
  }
}
