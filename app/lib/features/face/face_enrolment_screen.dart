import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';

import '../../core/api_client.dart';
import '../../core/permissions.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import '../auth/auth_controller.dart';
import 'face_api.dart';

/// HR view: who has enrolled their face, and the reset button for lost or changed faces.
class FaceEnrolmentScreen extends ConsumerStatefulWidget {
  const FaceEnrolmentScreen({super.key});

  @override
  ConsumerState<FaceEnrolmentScreen> createState() => _FaceEnrolmentScreenState();
}

class _FaceEnrolmentScreenState extends ConsumerState<FaceEnrolmentScreen> {
  List<EnrolmentRow>? _rows;
  String? _error;
  String _filter = 'all';

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final rows = await ref.read(faceApiProvider).enrolment();
      if (mounted) {
        setState(() {
          _rows = rows;
          _error = null;
        });
      }
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    }
  }

  Future<void> _reset(EnrolmentRow r) async {
    final yes = await showDialog<bool>(
      context: context,
      builder: (_) => AlertDialog(
        title: Text('Reset ${r.name}\'s face?'),
        content: const Text('Their saved face data is deleted. They will need to register again before they can check in with their face.'),
        actions: [
          TextButton(onPressed: () => Navigator.of(context).pop(false), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.of(context).pop(true), child: const Text('Reset face')),
        ],
      ),
    );
    if (yes != true) return;
    try {
      await ref.read(faceApiProvider).reset(r.employeeId);
      if (mounted) AppToast.show(context, 'Face reset for ${r.name}.', kind: ToastKind.success);
      _load();
    } on ApiException catch (e) {
      if (mounted) AppToast.show(context, e.message, kind: ToastKind.error);
    }
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final canReset = ref.watch(currentUserProvider).can(Perm.employeesManage);
    final all = _rows;
    final rows = all?.where((r) => _filter == 'all' || (_filter == 'enrolled' ? r.enrolled : !r.enrolled)).toList();
    final done = all?.where((r) => r.enrolled).length ?? 0;
    return Padding(
      padding: const EdgeInsets.all(24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          PageHeader(title: 'Register faces', subtitle: all == null ? 'Loading…' : '$done of ${all.length} employees have registered'),
          const SizedBox(height: 14),
          Wrap(
            spacing: 8,
            children: [
              for (final (key, label) in const [('all', 'All'), ('enrolled', 'Registered'), ('missing', 'Not registered')])
                ChoiceChip(label: Text(label), selected: _filter == key, onSelected: (_) => setState(() => _filter = key)),
            ],
          ),
          const SizedBox(height: 14),
          Expanded(
            child: _error != null
                ? ErrorView(message: _error!, onRetry: _load)
                : rows == null
                    ? const SkeletonList()
                    : rows.isEmpty
                        ? const EmptyState(icon: Icons.face_outlined, title: 'Nobody here', message: 'No employees match this filter.')
                        : ListView.separated(
                            itemCount: rows.length,
                            separatorBuilder: (_, _) => Divider(height: 1, color: c.border),
                            itemBuilder: (_, i) {
                              final r = rows[i];
                              return ListTile(
                                leading: AppAvatar(name: r.name, size: 36),
                                title: Text(r.name),
                                subtitle: Text('${r.code}  ·  ${r.branchName}  ·  ${faceModeLabel(r.faceMode)}'),
                                trailing: Row(
                                  mainAxisSize: MainAxisSize.min,
                                  children: [
                                    if (r.enrolled)
                                      AppBadge('Registered${r.enrolledAt == null ? '' : ' ${DateFormat('d MMM').format(r.enrolledAt!)}'}', color: AppColors.accent)
                                    else
                                      const AppBadge('Not registered', color: AppColors.warning),
                                    if (canReset && r.enrolled)
                                      IconButton(tooltip: 'Reset face', onPressed: () => _reset(r), icon: const Icon(Icons.restart_alt_rounded, size: 20)),
                                  ],
                                ),
                              );
                            },
                          ),
          ),
        ],
      ),
    );
  }
}
