import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/permissions.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import '../auth/auth_controller.dart';
import 'recognition_api.dart';

const _icons = <String, IconData>{
  'great_work': Icons.star_rounded,
  'team_player': Icons.groups_rounded,
  'helpful': Icons.volunteer_activism_rounded,
  'on_time': Icons.schedule_rounded,
  'customer': Icons.sentiment_very_satisfied_rounded,
};

/// The wall of praise: managers recognise good work; everyone in the branch can read it.
class RecognitionScreen extends ConsumerWidget {
  const RecognitionScreen({super.key});

  Future<void> _remove(BuildContext context, WidgetRef ref, Recognition r) async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Remove this recognition?'),
        content: Text('It is removed from the wall for ${r.employeeName} and everyone else.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Keep it')),
          FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Remove')),
        ],
      ),
    );
    if (ok != true) return;
    try {
      await ref.read(recognitionApiProvider).remove(r.id);
      ref.invalidate(recognitionWallProvider);
    } on ApiException catch (e) {
      if (context.mounted) showMessage(context, e.message, error: true);
    }
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final canGive = ref.watch(currentUserProvider).can(Perm.recognitionGive);
    final data = ref.watch(recognitionWallProvider);
    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        PageHeader(
          title: 'Recognition',
          subtitle: 'Good work, noticed and shared',
          actions: [
            if (canGive)
              FilledButton.icon(
                icon: const Icon(Icons.add),
                label: const Text('Recognise someone'),
                onPressed: () async {
                  final ok = await showDialog<bool>(context: context, builder: (_) => const RecognitionDialog());
                  if (ok == true) ref.invalidate(recognitionWallProvider);
                },
              ),
          ],
        ),
        const SizedBox(height: 16),
        ...data.when(
          loading: () => const [Center(child: CircularProgressIndicator())],
          error: (e, _) => [ErrorView(message: '$e', onRetry: () => ref.invalidate(recognitionWallProvider))],
          data: (items) => items.isEmpty
              ? [EmptyState(title: 'No recognitions yet', message: canGive ? 'Praise someone for good work.' : 'When a manager praises good work, it appears here.', icon: Icons.emoji_events_outlined)]
              : [for (final r in items) Padding(padding: const EdgeInsets.only(bottom: 12), child: RecognitionTile(item: r, onDelete: r.canDelete ? () => _remove(context, ref, r) : null))],
        ),
      ],
    );
  }
}

class RecognitionTile extends StatelessWidget {
  const RecognitionTile({super.key, required this.item, this.onDelete});

  final Recognition item;
  final VoidCallback? onDelete;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(color: c.surface, borderRadius: BorderRadius.circular(AppRadius.lg), border: Border.all(color: item.mine ? AppColors.warning : c.border)),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          CircleAvatar(radius: 21, backgroundColor: AppColors.warning, child: Icon(_icons[item.badge] ?? Icons.star_rounded, color: Colors.white, size: 22)),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('${item.mine ? 'You' : item.employeeName} · ${item.badgeName}', style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 15)),
                const SizedBox(height: 4),
                Text(item.message),
                const SizedBox(height: 4),
                Text('From ${item.fromName} · ${DateFormat('d MMM yyyy').format(item.createdAt)}', style: TextStyle(color: c.textMuted, fontSize: 12)),
              ],
            ),
          ),
          if (onDelete != null) IconButton(tooltip: 'Remove', onPressed: onDelete, icon: const Icon(Icons.delete_outline, size: 20)),
        ],
      ),
    );
  }
}

class RecognitionDialog extends ConsumerStatefulWidget {
  const RecognitionDialog({super.key});

  @override
  ConsumerState<RecognitionDialog> createState() => _RecognitionDialogState();
}

class _RecognitionDialogState extends ConsumerState<RecognitionDialog> {
  final _form = GlobalKey<FormState>();
  final _message = TextEditingController();
  List<Recipient>? _people;
  String? _person;
  String _badge = 'great_work';
  String? _error;
  bool _saving = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final people = await ref.read(recognitionApiProvider).people();
      if (mounted) setState(() => _people = people);
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    }
  }

  @override
  void dispose() {
    _message.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    if (!_form.currentState!.validate()) return;
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await ref.read(recognitionApiProvider).give(_person!, _badge, _message.text.trim());
      if (mounted) Navigator.of(context).pop(true);
    } on ApiException catch (e) {
      if (mounted) {
        setState(() {
          _saving = false;
          _error = e.message;
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final people = _people;
    return AlertDialog(
      title: const Text('Recognise someone'),
      content: SizedBox(
        width: 440,
        child: Form(
          key: _form,
          child: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                if (people == null && _error == null) const LinearProgressIndicator(),
                DropdownButtonFormField<String>(
                  initialValue: _person,
                  isExpanded: true,
                  decoration: const InputDecoration(labelText: 'Person'),
                  items: [for (final p in people ?? const <Recipient>[]) DropdownMenuItem(value: p.id, child: Text('${p.name} · ${p.branch}', overflow: TextOverflow.ellipsis))],
                  onChanged: (v) => _person = v,
                  validator: (v) => v == null ? 'Choose a person.' : null,
                ),
                const SizedBox(height: 14),
                DropdownButtonFormField<String>(
                  initialValue: _badge,
                  decoration: const InputDecoration(labelText: 'For'),
                  items: [for (final b in badgeNames.entries) DropdownMenuItem(value: b.key, child: Text(b.value))],
                  onChanged: (v) => _badge = v ?? _badge,
                ),
                const SizedBox(height: 14),
                TextFormField(
                  controller: _message,
                  maxLength: 300,
                  maxLines: 3,
                  decoration: const InputDecoration(labelText: 'What was good?'),
                  validator: (v) => (v ?? '').trim().length < 3 ? 'Write a few words.' : null,
                ),
                if (_error != null) Text(_error!, style: const TextStyle(color: AppColors.danger)),
              ],
            ),
          ),
        ),
      ),
      actions: [
        TextButton(onPressed: _saving ? null : () => Navigator.of(context).pop(false), child: const Text('Cancel')),
        FilledButton(onPressed: _saving ? null : _save, child: const Text('Send')),
      ],
    );
  }
}

/// Dashboard card with my latest praise. Takes no space until there is one.
class MyRecognitionCard extends ConsumerWidget {
  const MyRecognitionCard({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final items = ref.watch(myRecognitionsProvider).value ?? const <Recognition>[];
    if (items.isEmpty) return const SizedBox.shrink();
    return Padding(
      padding: const EdgeInsets.only(top: 20),
      child: SectionCard(
        title: 'Recognition for you',
        trailing: TextButton(onPressed: () => context.go('/recognition'), child: const Text('See all')),
        child: Column(children: [for (final r in items.take(3)) Padding(padding: const EdgeInsets.only(bottom: 8), child: RecognitionTile(item: r))]),
      ),
    );
  }
}
